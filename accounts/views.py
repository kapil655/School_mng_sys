from decimal import Decimal, InvalidOperation
from datetime import timedelta
import json

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from dateutil.relativedelta import relativedelta

from academics.models import AcademicYear, Class, ClassSubject, Subject
from students.models import Student

from .decorators import role_required
from .forms import (
    LoginForm, ProfileForm, RegisterForm, UserForm,
    get_teacher_class_subjects, TeacherForm, StudentForm,
    GradeForm, HomeworkForm, TestForm, ResultMarksForm,
)
from .models import Profile, User
from timetable.forms import PeriodForm
from exams.forms import ExamScheduleForm
from notices.forms import NoticeForm, SchoolEventForm


# ============================================================
# AUTH VIEWS
# ============================================================
@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.get_user()
        if user.is_currently_blocked():
            messages.error(request, 'This account is currently blocked. Contact an administrator.')
            return render(request, 'accounts/login.html', {'form': form})
        login(request, user)
        messages.success(request, f"Welcome back, {user.first_name or user.email}!")
        return redirect(request.GET.get('next') or 'accounts:dashboard')
    return render(request, 'accounts/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('accounts:login')


@require_http_methods(['GET', 'POST'])
def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = RegisterForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()

                # Create Profile for every user (idempotent with post_save signal)
                profile, _ = Profile.objects.get_or_create(user=user)

                role = user.role

                if role == 'STUDENT':
                    class_obj = getattr(user, '_selected_class', None)
                    section = class_obj.sections.first() if class_obj else None
                    current_year = AcademicYear.get_current()
                    from academics.models import Grade
                    grade = Grade.objects.filter(
                        grade_number=class_obj.order
                    ).first() if class_obj else None

                    student, created = Student.objects.get_or_create(
                        user=user,
                        defaults={
                            'section': section,
                            'academic_year': current_year,
                            'grade': grade,
                            'roll_number': f"C{user.id}R1",
                        },
                    )
                    if not created:
                        updated = False
                        if section and student.section != section:
                            student.section = section
                            updated = True
                        if current_year and student.academic_year != current_year:
                            student.academic_year = current_year
                            updated = True
                        if grade and student.grade != grade:
                            student.grade = grade
                            updated = True
                        if updated:
                            student.save()

                elif role == 'TEACHER':
                    from teachers.models import Teacher

                    teacher_subject = getattr(user, '_teacher_subject', None)
                    teacher, _ = Teacher.objects.get_or_create(
                        user=user,
                        defaults={'employee_id': f"T-{user.id:06d}"},
                    )
                    if teacher_subject:
                        teacher.assigned_classes.add(teacher_subject)

                elif role == 'PARENT':
                    child = getattr(user, '_selected_child', None)
                    if child:
                        profile.child = child
                        profile.save()
        except IntegrityError:
            form.add_error(
                None,
                "Could not complete registration due to a duplicate account or profile record. Please try again.",
            )
            return render(request, 'accounts/register.html', {
                'form': form,
                'cs_data_json': _build_cs_data_json(),
            })

        messages.success(request, "Account created successfully! Please log in.")
        return redirect('accounts:login')

    return render(request, 'accounts/register.html', {
        'form': form,
        'cs_data_json': _build_cs_data_json(),
    })


def _build_cs_data_json():
    all_cs = get_teacher_class_subjects()

    cs_data = [
        {
            'id': cs.id,
            'class_id': cs.class_obj_id,
            'class_name': cs.class_obj.name,
            'subject_name': cs.subject.name,
            'subject_code': cs.subject.code,
            'is_claimed': cs.teachers.exists(),
        }
        for cs in all_cs
    ]
    return json.dumps(cs_data, cls=DjangoJSONEncoder)


@require_http_methods(['GET'])
def teacher_subjects_api(request):
    class_id = request.GET.get('class_id', '').strip()
    if not class_id.isdigit():
        return JsonResponse(
            {'error': 'A valid class_id is required.'},
            status=400,
        )

    subjects = [
        {
            'id': mapping.id,
            'class_id': mapping.class_obj_id,
            'class_name': mapping.class_obj.name,
            'subject_name': mapping.subject.name,
            'subject_code': mapping.subject.code,
            'is_claimed': mapping.teachers.exists(),
        }
        for mapping in get_teacher_class_subjects()
        if mapping.class_obj_id == int(class_id)
    ]
    return JsonResponse({'subjects': subjects})


# ============================================================
# MASTER DASHBOARD ROUTER
# ============================================================
@login_required
def dashboard(request):
    user = request.user

    if user.role == 'TEACHER' and hasattr(user, 'teacher'):
        return _teacher_dashboard(request)
    if user.role == 'STUDENT':
        return _student_dashboard(request)
    if user.role == 'PARENT':
        return _parent_dashboard(request)
    if user.role == 'ACCOUNTANT':
        return redirect('fees:accountant_dashboard')
    if user.role == 'LIBRARIAN':
        return redirect('library:dashboard')
    if user.is_superuser or user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL'):
        return _admin_dashboard(request)

    return render(request, 'dashboards/fallback.html', {'user': user})


# ============================================================
# ADMIN DASHBOARD
# ============================================================
def _admin_dashboard(request):
    from notices.models import Notice

    active_notices = Notice.objects.filter(is_active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    ).order_by('-is_pinned', '-date_posted')[:5]
    return render(request, 'accounts/dashboard.html', {
        'active_notices': active_notices,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def schedule_periods(request, pk=None):
    from timetable.models import Period, TimetableEntry

    period = get_object_or_404(Period, pk=pk) if pk else None
    form = PeriodForm(request.POST or None, instance=period)
    if request.method == 'POST' and form.is_valid():
        if period:
            TimetableEntry.objects.filter(period=period).delete()
        period = form.save()
        if all((period.academic_year_id, period.section_id, period.subject_id)):
            TimetableEntry.objects.update_or_create(
                academic_year=period.academic_year,
                section=period.section,
                day=period.day,
                period=period,
                defaults={
                    'class_obj': period.class_obj,
                    'subject': period.subject,
                    'teacher': period.teacher,
                },
            )
        messages.success(request, 'Period saved successfully.')
        return redirect('accounts:schedule_periods')

    periods = Period.objects.select_related(
        'class_obj', 'section', 'subject', 'teacher__user', 'academic_year'
    ).order_by('day', 'order', 'start_time')
    return render(request, 'accounts/schedule_periods.html', {
        'form': form,
        'periods': periods,
        'editing_period': period,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_period(request, pk):
    from timetable.models import Period

    period = get_object_or_404(Period, pk=pk)
    period.delete()
    messages.success(request, 'Period deleted.')
    return redirect('accounts:schedule_periods')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def publish_marks(request):
    from exams.models import Result
    from teachers.models import ExamMarkSubmission

    results = Result.objects.select_related(
        'student', 'submission__class_subject__class_obj',
        'submission__class_subject__subject', 'submission__teacher__user',
    ).filter(
        submission__status=ExamMarkSubmission.Status.APPROVED,
    ).order_by('submission__exam_name', 'student__first_name')
    selected_grade = request.GET.get('grade', '').strip()
    selected_exam = request.GET.get('exam', '').strip()
    if selected_grade.isdigit():
        results = results.filter(
            submission__class_subject__class_obj_id=selected_grade
        )
    if selected_exam.isdigit():
        results = results.filter(submission_id=selected_exam)

    if request.method == 'POST':
        selected_grade = request.POST.get('grade', '').strip()
        selected_exam = request.POST.get('exam', '').strip()
        if (
            (selected_grade and not selected_grade.isdigit())
            or (selected_exam and not selected_exam.isdigit())
        ):
            messages.error(request, 'Select a valid grade and exam filter.')
            return redirect('accounts:publish_marks')
        filters = {}
        if selected_grade.isdigit():
            filters['class_subject__class_obj_id'] = selected_grade
        if selected_exam.isdigit():
            filters['pk'] = selected_exam
        submissions = ExamMarkSubmission.objects.filter(
            status=ExamMarkSubmission.Status.APPROVED,
            **filters,
        )
        action = request.POST.get('action')
        if action == 'publish_all':
            eligible = Result.objects.filter(
                submission__in=submissions,
                is_published=False,
            )
            published_count = eligible.update(
                is_published=True,
                published_at=timezone.now(),
                published_by=request.user,
            )
            if published_count:
                messages.success(request, f'Published {published_count} result(s).')
            else:
                messages.info(request, 'There are no approved unpublished results to publish.')
            return redirect(
                f"{reverse('accounts:publish_marks')}?grade={selected_grade}&exam={selected_exam}"
            )

        result_id = request.POST.get('result_id', '').strip()
        result = get_object_or_404(Result, pk=result_id, is_published=False)
        if result.submission.status != ExamMarkSubmission.Status.APPROVED:
            messages.error(request, 'Only results from approved submissions can be edited.')
            return redirect('accounts:publish_marks')
        form = ResultMarksForm(request.POST, instance=result)
        if form.is_valid():
            form.save()
            messages.success(request, 'Marks updated successfully.')
            return redirect(
                f"{reverse('accounts:publish_marks')}?grade={selected_grade}&exam={selected_exam}"
            )
        rows = [{
            'result': item,
            'form': form if item.pk == result.pk else ResultMarksForm(instance=item),
        } for item in results]
    else:
        rows = [{'result': item, 'form': ResultMarksForm(instance=item)} for item in results]

    return render(request, 'accounts/publish_marks.html', {
        'rows': rows,
        'grades': Class.objects.all(),
        'exams': ExamMarkSubmission.objects.filter(
            status=ExamMarkSubmission.Status.APPROVED
        ).select_related('class_subject__class_obj').order_by('-created_at'),
        'selected_grade': selected_grade,
        'selected_exam': selected_exam,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def make_notices(request, pk=None):
    from notices.models import Notice

    notice = get_object_or_404(Notice, pk=pk) if pk else None
    form = NoticeForm(request.POST or None, instance=notice)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        if not item.pk:
            item.created_by = request.user
        item.save()
        messages.success(request, 'Notice saved successfully.')
        return redirect('accounts:make_notices')
    notices = Notice.objects.select_related('target_grade', 'created_by').order_by(
        '-is_pinned', '-date_posted'
    )
    return render(request, 'accounts/make_notices.html', {
        'form': form,
        'notices': notices,
        'editing_notice': notice,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_notice(request, pk):
    from notices.models import Notice

    notice = get_object_or_404(Notice, pk=pk)
    notice.delete()
    messages.success(request, 'Notice deleted.')
    return redirect('accounts:make_notices')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def toggle_notice_pin(request, pk):
    from notices.models import Notice

    notice = get_object_or_404(Notice, pk=pk)
    notice.is_pinned = not notice.is_pinned
    notice.save(update_fields=['is_pinned'])
    messages.success(request, 'Notice pin updated.')
    return redirect('accounts:make_notices')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def exam_schedule(request, pk=None):
    from exams.models import ExamSchedule

    schedule = get_object_or_404(ExamSchedule, pk=pk) if pk else None
    form = ExamScheduleForm(request.POST or None, instance=schedule)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Exam schedule saved successfully.')
        return redirect('accounts:exam_schedule')
    schedules = ExamSchedule.objects.select_related('grade', 'subject')
    return render(request, 'accounts/exam_schedule.html', {
        'form': form,
        'schedules': schedules,
        'editing_schedule': schedule,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_exam_schedule(request, pk):
    from exams.models import ExamSchedule

    get_object_or_404(ExamSchedule, pk=pk).delete()
    messages.success(request, 'Exam schedule deleted.')
    return redirect('accounts:exam_schedule')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def attendance_overview(request):
    from attendance.models import StudentAttendance

    grades = Class.objects.annotate(
        total=Count('sections__attendances'),
        present=Count('sections__attendances', filter=Q(sections__attendances__status='P')),
        absent=Count('sections__attendances', filter=Q(sections__attendances__status='A')),
        late=Count('sections__attendances', filter=Q(sections__attendances__status='L')),
    ).order_by('order', 'name')
    today = timezone.localdate()
    today_records = StudentAttendance.objects.filter(date=today)
    return render(request, 'accounts/attendance_overview.html', {
        'grades': grades,
        'today': today,
        'today_present': today_records.filter(status='P').count(),
        'today_absent': today_records.filter(status='A').count(),
        'today_late': today_records.filter(status='L').count(),
        'today_total': today_records.count(),
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def school_events(request, pk=None):
    from notices.models import SchoolEvent

    event = get_object_or_404(SchoolEvent, pk=pk) if pk else None
    form = SchoolEventForm(request.POST or None, instance=event)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'School event saved successfully.')
        return redirect('accounts:school_events')
    return render(request, 'accounts/school_events.html', {
        'form': form,
        'events': SchoolEvent.objects.all(),
        'editing_event': event,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_school_event(request, pk):
    from notices.models import SchoolEvent

    get_object_or_404(SchoolEvent, pk=pk).delete()
    messages.success(request, 'School event deleted.')
    return redirect('accounts:school_events')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def admin_reports(request):
    from exams.models import ExamSchedule, Result
    from notices.models import Notice
    from teachers.models import Homework, Teacher, Test

    context = {
        'student_count': Student.objects.filter(user__role='STUDENT').count(),
        'teacher_count': Teacher.objects.count(),
        'homework_count': Homework.objects.count(),
        'test_count': Test.objects.count(),
        'exam_count': ExamSchedule.objects.count(),
        'published_results': Result.objects.filter(is_published=True).count(),
        'notice_count': Notice.objects.filter(is_active=True).count(),
        'blocked_count': User.objects.filter(is_blocked=True).filter(
            Q(blocked_until__isnull=True) | Q(blocked_until__gt=timezone.now())
        ).count(),
    }
    return render(request, 'accounts/admin_reports.html', context)


# ============================================================
# ADMIN TEACHER / STUDENT MANAGEMENT
# ============================================================
def _admin_form(request, form_class, template_name, success_url, instance=None):
    form = form_class(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Saved successfully.')
        return redirect(success_url)
    return render(request, template_name, {
        'form': form,
        'object': instance,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def manage_teachers(request):
    from teachers.models import Teacher

    search = request.GET.get('q', '').strip()
    teachers = Teacher.objects.select_related('user').prefetch_related(
        'assigned_classes__subject', 'assigned_classes__class_obj'
    ).order_by('employee_id')
    if search:
        teachers = teachers.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__email__icontains=search)
            | Q(employee_id__icontains=search)
        )
    return render(request, 'accounts/manage_teachers.html', {
        'teachers': teachers,
        'search': search,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def add_teacher(request):
    return _admin_form(
        request, TeacherForm, 'accounts/add_teacher.html', 'accounts:manage_teachers'
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def edit_teacher(request, pk):
    from teachers.models import Teacher

    teacher = get_object_or_404(Teacher, pk=pk)
    return _admin_form(
        request, TeacherForm, 'accounts/add_teacher.html',
        'accounts:manage_teachers', instance=teacher,
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_teacher(request, pk):
    from teachers.models import Teacher

    teacher = get_object_or_404(Teacher, pk=pk)
    name = teacher.user.get_full_name()
    teacher.user.delete()
    messages.success(request, f'{name} has been deleted.')
    return redirect('accounts:manage_teachers')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def all_grades(request):
    from academics.models import Grade

    edit_id = request.POST.get('grade_id') if request.method == 'POST' else None
    edit_instance = (
        get_object_or_404(Grade, pk=edit_id)
        if edit_id and edit_id.isdigit()
        else None
    )
    form = GradeForm(request.POST or None, instance=edit_instance)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Grade saved successfully.')
        return redirect('accounts:all_grades')
    grades = Grade.objects.annotate(
        student_count=Count('students', distinct=True),
    ).prefetch_related(
        'sections',
        'teacher_assignments__teacher__user',
        'teacher_assignments__subject',
    ).order_by('grade_number')
    editing_grade_id = request.GET.get('edit')
    editing_grade = None
    if editing_grade_id and editing_grade_id.isdigit():
        editing_grade = get_object_or_404(Grade, pk=editing_grade_id)
        form = GradeForm(instance=editing_grade)
    return render(request, 'accounts/all_grades.html', {
        'grades': grades,
        'form': form,
        'editing_grade': editing_grade,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def add_grade(request):
    return redirect('accounts:all_grades')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def edit_grade(request, pk):
    from academics.models import Grade

    return redirect(f"{reverse('accounts:all_grades')}?edit={get_object_or_404(Grade, pk=pk).pk}")


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_grade(request, pk):
    from academics.models import Grade

    grade = get_object_or_404(Grade, pk=pk)
    grade.delete()
    messages.success(request, 'Grade/Class deleted.')
    return redirect('accounts:all_grades')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def all_homework(request):
    from teachers.models import Homework

    homework = Homework.objects.select_related(
        'class_subject__class_obj',
        'class_subject__subject',
        'teacher__user',
    ).order_by('-assigned_on', '-pk')
    return render(request, 'accounts/all_homework.html', {'homework': homework})


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def add_homework(request):
    return _admin_form(
        request, HomeworkForm, 'accounts/homework_form.html',
        'accounts:all_homework',
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def edit_homework(request, pk):
    from teachers.models import Homework

    homework = get_object_or_404(Homework, pk=pk)
    return _admin_form(
        request, HomeworkForm, 'accounts/homework_form.html',
        'accounts:all_homework', instance=homework,
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_homework(request, pk):
    from teachers.models import Homework

    homework = get_object_or_404(Homework, pk=pk)
    homework.delete()
    messages.success(request, 'Homework deleted.')
    return redirect('accounts:all_homework')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def all_tests(request):
    from teachers.models import Test

    tests = Test.objects.select_related(
        'class_subject__class_obj',
        'class_subject__subject',
        'teacher__user',
    ).order_by('-date', '-pk')
    return render(request, 'accounts/all_tests.html', {
        'tests': tests,
        'today': timezone.localdate(),
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def add_test(request):
    return _admin_form(
        request, TestForm, 'accounts/test_form.html', 'accounts:all_tests'
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def edit_test(request, pk):
    from teachers.models import Test

    test = get_object_or_404(Test, pk=pk)
    return _admin_form(
        request, TestForm, 'accounts/test_form.html',
        'accounts:all_tests', instance=test,
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_test(request, pk):
    from teachers.models import Test

    test = get_object_or_404(Test, pk=pk)
    test.delete()
    messages.success(request, 'Test deleted.')
    return redirect('accounts:all_tests')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def manage_students(request):
    search = request.GET.get('q', '').strip()
    students = Student.objects.select_related(
        'user', 'section__class_obj', 'academic_year', 'grade'
    ).filter(
        user__is_active=True,
    ).order_by('roll_number')
    if search:
        students = students.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__email__icontains=search)
            | Q(roll_number__icontains=search)
        )
    return render(request, 'accounts/manage_students.html', {
        'students': students,
        'search': search,
    })


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def add_student(request):
    return _admin_form(
        request, StudentForm, 'accounts/add_student.html',
        'accounts:manage_students',
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def edit_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    return _admin_form(
        request, StudentForm, 'accounts/add_student.html',
        'accounts:manage_students', instance=student,
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    name = student.user.get_full_name()
    student.user.delete()
    messages.success(request, f'{name} has been removed.')
    return redirect('accounts:manage_students')


def _set_block(request, user, unit, duration, reason):
    if unit == 'permanent':
        blocked_until = None
    else:
        try:
            duration = int(duration)
        except (TypeError, ValueError):
            messages.error(request, 'Duration must be a positive whole number.')
            return False
        if duration <= 0:
            messages.error(request, 'Duration must be a positive whole number.')
            return False

        now = timezone.now()
        if unit == 'hours':
            blocked_until = now + timedelta(hours=duration)
        elif unit == 'days':
            blocked_until = now + timedelta(days=duration)
        elif unit == 'weeks':
            blocked_until = now + timedelta(weeks=duration)
        elif unit == 'months':
            blocked_until = now + relativedelta(months=duration)
        elif unit == 'years':
            blocked_until = now + relativedelta(years=duration)
        else:
            messages.error(request, 'Select a valid block duration.')
            return False

    user.is_blocked = True
    user.blocked_until = blocked_until
    user.block_reason = reason
    user.save(update_fields=['is_blocked', 'blocked_until', 'block_reason'])
    return True


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def block_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    unit = request.POST.get('unit', 'permanent').strip()
    duration = request.POST.get('duration', '').strip()
    reason = request.POST.get('reason', '').strip()
    if _set_block(request, student.user, unit, duration, reason):
        messages.success(request, f'{student.user.get_full_name()} has been blocked.')
    return redirect('accounts:manage_students')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def unblock_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    student.user.is_blocked = False
    student.user.blocked_until = None
    student.user.block_reason = ''
    student.user.save(update_fields=['is_blocked', 'blocked_until', 'block_reason'])
    messages.success(request, f'{student.user.get_full_name()} has been unblocked.')
    return redirect('accounts:manage_students')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def block_teacher(request, pk):
    from teachers.models import Teacher

    teacher = get_object_or_404(Teacher, pk=pk)
    unit = request.POST.get('unit', 'permanent').strip()
    duration = request.POST.get('duration', '').strip()
    reason = request.POST.get('reason', '').strip()
    if _set_block(request, teacher.user, unit, duration, reason):
        messages.success(request, f'{teacher.user.get_full_name()} has been blocked.')
    return redirect('accounts:manage_teachers')


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def unblock_teacher(request, pk):
    from teachers.models import Teacher

    teacher = get_object_or_404(Teacher, pk=pk)
    teacher.user.is_blocked = False
    teacher.user.blocked_until = None
    teacher.user.block_reason = ''
    teacher.user.save(update_fields=['is_blocked', 'blocked_until', 'block_reason'])
    messages.success(request, f'{teacher.user.get_full_name()} has been unblocked.')
    return redirect('accounts:manage_teachers')


# ============================================================
# TEACHER DASHBOARD
# ============================================================
def _teacher_dashboard(request):
    from attendance.models import StudentAttendance, TeacherAttendance
    from teachers.models import (
        ExamMarkSubmission, Feedback, Grade, Homework, Test,
    )

    teacher = request.user.teacher
    today = timezone.localdate()

    my_class_subjects = teacher.assigned_classes.select_related(
        'class_obj', 'subject', 'academic_year'
    )

    my_students_count = User.objects.filter(
        role='STUDENT',
        is_active=True,
        student_profile__section__class_obj__in=my_class_subjects.values('class_obj'),
    ).distinct().count()

    context = {
        'teacher': teacher,
        'today': today,
        'self_attendance_today': TeacherAttendance.objects.filter(
            teacher=teacher, date=today).first(),
        'my_class_subjects': my_class_subjects,
        'my_students_count': my_students_count,
        'my_pending_submissions': ExamMarkSubmission.objects.filter(
            teacher=teacher, status='DRAFT').count(),
        'my_rejected_submissions': ExamMarkSubmission.objects.filter(
            teacher=teacher, status='REJECTED').count(),
        'my_approved_submissions': ExamMarkSubmission.objects.filter(
            teacher=teacher, status='APPROVED').count(),
        'my_homework_count': Homework.objects.filter(
            teacher=teacher, is_active=True).count(),
        'my_test_count': Test.objects.filter(teacher=teacher).count(),
        'my_grades_count': Grade.objects.filter(created_by=teacher).count(),
        'my_feedback_count': Feedback.objects.filter(teacher=teacher).count(),
        'today_student_marked': StudentAttendance.objects.filter(
            marked_by=teacher, date=today).count(),
    }
    return render(request, 'dashboards/teacher.html', context)


# ============================================================
# STUDENT DASHBOARD
# ============================================================
def _student_dashboard(request):
    from academics.models import ClassSubject
    from attendance.models import StudentAttendance
    from exams.models import Result
    from teachers.models import Feedback, Grade, Homework, Test, TestMark

    user = request.user
    student, _ = Student.objects.get_or_create(
        user=user,
        defaults={'roll_number': f'C{user.id}R1'},
    )
    today = timezone.localdate()

    if student.section and student.academic_year:
        class_subjects = ClassSubject.objects.filter(
            class_obj=student.section.class_obj,
            academic_year=student.academic_year,
        ).select_related('subject')
    else:
        class_subjects = ClassSubject.objects.none()

    att_qs = StudentAttendance.objects.filter(student=user)
    att_total = att_qs.count()
    att_present = att_qs.filter(status='P').count()
    att_pct = round(att_present / att_total * 100, 1) if att_total else 0

    published_results = Result.objects.filter(
        student=user, is_published=True
    ).select_related(
        'submission__class_subject__subject', 'academic_year'
    ).order_by('-created_at')

    context = {
        'student': student,
        'today': today,
        'att_pct': att_pct,
        'att_total': att_total,
        'att_present': att_present,
        'att_today': att_qs.filter(date=today).first(),
        'grade_count': Grade.objects.filter(student=user).count(),
        'feedback_count': Feedback.objects.filter(student=user).count(),
        'homework_count': Homework.objects.filter(
            class_subject__in=class_subjects, is_active=True).count(),
        'active_homework': Homework.objects.filter(
            class_subject__in=class_subjects, is_active=True).count(),
        'test_count': Test.objects.filter(class_subject__in=class_subjects).count(),
        'test_mark_count': TestMark.objects.filter(student=user).count(),
        'result_count': published_results.count(),
        'avg_pct': round(published_results.aggregate(avg=Avg('percentage'))['avg'] or 0, 1),
        'recent_homework': Homework.objects.filter(
            class_subject__in=class_subjects, is_active=True
        ).select_related('class_subject__subject').order_by('-assigned_on')[:3],
        'published_results': published_results[:5],
        'library_books': 0,
    }
    return render(request, 'dashboards/student.html', context)


# ============================================================
# PARENT DASHBOARD + VIEWS
# ============================================================
@login_required
def parent_dashboard(request):
    from academics.models import AcademicYear, ClassSubject
    from attendance.models import StudentAttendance
    from exams.models import Result
    from fees.models import Invoice
    from notices.models import Notice
    from teachers.models import Grade, Homework, TestMark

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child

    if not child:
        return render(request, 'dashboards/parent.html', {
            'parent': request.user,
            'error': "No child linked to your account. Please contact Admin.",
        })

    student_profile = getattr(child, 'student_profile', None)
    section = student_profile.section if student_profile else None
    class_obj = section.class_obj if section else None
    current_year = AcademicYear.get_current()

    att_records = StudentAttendance.objects.filter(student=child).order_by('-date')
    att_total = att_records.count()
    att_present = att_records.filter(status='P').count()
    att_pct = round((att_present / att_total * 100) if att_total else 0, 1)

    grades = Grade.objects.filter(student=child).select_related(
        'class_subject__subject', 'class_subject__class_obj', 'created_by__user'
    ).order_by('-created_at')

    invoices = Invoice.objects.filter(student=child).select_related(
        'fee_structure__category', 'fee_structure__class_obj'
    ).order_by('-created_at')
    unpaid_count = invoices.exclude(status='PAID').count()

    results = Result.objects.filter(
        student=child, is_published=True
    ).select_related(
        'submission__class_subject__subject', 'submission__academic_year'
    ).order_by('-created_at')

    class_teacher = None
    if class_obj and current_year:
        cs = ClassSubject.objects.filter(
            class_obj=class_obj, academic_year=current_year
        ).prefetch_related('teachers__user').first()
        if cs:
            class_teacher = cs.teachers.first()

    class_subjects = ClassSubject.objects.filter(
        class_obj=class_obj, academic_year=current_year
    ).select_related('subject') if class_obj else ClassSubject.objects.none()
    homeworks = Homework.objects.filter(
        class_subject__in=class_subjects, is_active=True
    ).select_related('class_subject__subject').order_by('-assigned_on')

    test_marks = TestMark.objects.filter(student=child).select_related(
        'test', 'test__class_subject__subject'
    ).order_by('-test__date')

    subject_grades = {}
    for g in grades:
        subj = g.class_subject.subject.name
        subject_grades.setdefault(subj, []).append(g)

    notices = Notice.objects.filter(
        is_active=True, audience__in=['ALL', 'PARENTS']
    ).order_by('-date_posted')[:5]

    return render(request, 'dashboards/parent.html', {
        'parent': request.user,
        'child': child,
        'student_profile': student_profile,
        'section': section,
        'class_obj': class_obj,
        'class_teacher': class_teacher,
        'att_pct': att_pct,
        'att_total': att_total,
        'att_present': att_present,
        'att_records': att_records[:20],
        'grades': grades,
        'grade_count': grades.count(),
        'subject_grades': subject_grades,
        'invoices': invoices,
        'unpaid_count': unpaid_count,
        'results': results,
        'result_count': results.count(),
        'homeworks': homeworks,
        'test_marks': test_marks,
        'test_marks_count': test_marks.count(),
        'today': timezone.localdate(),
        'notices': notices,
    })


def _parent_dashboard(request):
    return parent_dashboard(request)


@login_required
def parent_attendance(request):
    from attendance.models import StudentAttendance

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')
    records = StudentAttendance.objects.filter(student=child).order_by('-date')
    total = records.count()
    present = records.filter(status='P').count()
    pct = round((present / total * 100) if total else 0, 1)
    return render(request, 'dashboards/parent_attendance.html', {
        'parent': request.user, 'child': child,
        'records': records, 'total': total, 'present': present, 'pct': pct,
    })


@login_required
def parent_grades(request):
    from teachers.models import Grade, TestMark

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')
    grades = Grade.objects.filter(student=child).select_related(
        'class_subject__subject', 'class_subject__class_obj', 'created_by__user'
    ).order_by('-created_at')

    test_marks = TestMark.objects.filter(student=child).select_related(
        'test', 'test__class_subject__subject'
    ).order_by('-test__date')

    subject_grades = {}
    for g in grades:
        subj = g.class_subject.subject.name
        subject_grades.setdefault(subj, []).append(g)
    return render(request, 'dashboards/parent_grades.html', {
        'parent': request.user, 'child': child,
        'grades': grades,
        'test_marks': test_marks,
        'subject_grades': subject_grades,
    })


@login_required
def parent_results(request):
    from exams.models import Result

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')
    results = Result.objects.filter(
        student=child, is_published=True
    ).select_related('submission__class_subject__subject', 'submission__academic_year')
    return render(request, 'dashboards/parent_results.html', {
        'parent': request.user, 'child': child, 'results': results,
    })


@login_required
def parent_fees(request):
    from fees.models import Invoice, ParentCredit

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')
    invoices = Invoice.objects.filter(student=child).select_related(
        'fee_structure__category', 'fee_structure__class_obj'
    ).order_by('-created_at')
    credits = ParentCredit.objects.filter(student=child).order_by('-created_at')
    return render(request, 'dashboards/parent_fees.html', {
        'parent': request.user, 'child': child,
        'invoices': invoices, 'credits': credits,
    })


@login_required
def parent_pay_invoice(request, invoice_id):
    from fees.models import Invoice, ParentCredit, Payment

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')

    if request.method != 'POST':
        return redirect('accounts:parent_fees')

    raw_amount = request.POST.get('amount', '').strip()
    reference = request.POST.get('reference', '').strip() or None
    overpay_action = request.POST.get('overpay_action', 'CARRY')

    if not raw_amount:
        messages.error(request, "Please enter an amount.")
        return redirect('accounts:parent_fees')

    try:
        amount = Decimal(raw_amount)
    except (InvalidOperation, ValueError):
        messages.error(request, "Invalid amount entered.")
        return redirect('accounts:parent_fees')

    if amount <= 0:
        messages.error(request, "Amount must be greater than 0.")
        return redirect('accounts:parent_fees')

    with transaction.atomic():
        invoice = get_object_or_404(
            Invoice.objects.select_for_update(),
            pk=invoice_id,
            student=child,
        )

        if invoice.status == 'PAID':
            messages.info(request, "This invoice is already fully paid.")
            return redirect('accounts:parent_fees')

        remaining = invoice.amount_due - invoice.amount_paid
        ref = reference or f"ONLINE-{invoice.id}-{int(timezone.now().timestamp())}"

        if amount < remaining:
            Payment.objects.create(
                invoice=invoice,
                amount=amount,
                payment_date=timezone.now(),
                reference=ref,
            )
            invoice.amount_paid += amount
            invoice.save()
            messages.success(request, f"✅ Partial payment of Rs. {amount} recorded.")
            return redirect('accounts:parent_fees')

        if amount == remaining:
            Payment.objects.create(
                invoice=invoice,
                amount=amount,
                payment_date=timezone.now(),
                reference=ref,
            )
            invoice.amount_paid = invoice.amount_due
            invoice.save()
            messages.success(request, f"🎉 Full payment of Rs. {amount} received! Invoice PAID.")
            return redirect('accounts:parent_fees')

        excess = amount - remaining
        Payment.objects.create(
            invoice=invoice,
            amount=amount,
            payment_date=timezone.now(),
            reference=ref,
        )
        invoice.amount_paid = invoice.amount_due
        invoice.save()

        ParentCredit.objects.create(
            student=child,
            amount=excess,
            source_invoice=invoice,
            status=(
                ParentCredit.Status.CARRIED if overpay_action == 'CARRY'
                else ParentCredit.Status.REFUNDED if overpay_action == 'REFUND'
                else ParentCredit.Status.PENDING
            ),
            decision_at=timezone.now() if overpay_action in ('CARRY', 'REFUND') else None,
        )

    if overpay_action == 'CARRY':
        messages.success(
            request,
            f"✅ Paid Rs. {amount}. Rs. {excess} has been carried forward to the next invoice.",
        )
    elif overpay_action == 'REFUND':
        messages.success(
            request,
            f"✅ Paid Rs. {amount}. Rs. {excess} marked for refund — admin will process.",
        )
    else:
        messages.success(
            request,
            f"✅ Paid Rs. {amount}. Rs. {excess} pending your decision.",
        )
    return redirect('accounts:parent_fees')


@login_required
def parent_homework(request):
    from academics.models import AcademicYear, ClassSubject
    from teachers.models import Homework

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')
    student_profile = getattr(child, 'student_profile', None)
    current_year = AcademicYear.get_current()
    class_subjects = ClassSubject.objects.filter(
        class_obj=student_profile.section.class_obj if student_profile and student_profile.section else None,
        academic_year=current_year
    ) if student_profile and student_profile.section else ClassSubject.objects.none()
    homeworks = Homework.objects.filter(
        class_subject__in=class_subjects, is_active=True
    ).select_related('class_subject__subject', 'teacher__user').order_by('-assigned_on')
    return render(request, 'dashboards/parent_homework.html', {
        'parent': request.user, 'child': child,
        'homeworks': homeworks, 'today': timezone.localdate(),
    })


# ============================================================
# PROFILE VIEWS
# ============================================================
@login_required
def profile_view(request):
    return render(request, 'accounts/profile.html', {'user': request.user})


@login_required
@require_http_methods(['GET', 'POST'])
def profile_edit(request):
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)
    user_form = UserForm(request.POST or None, request.FILES or None, instance=user)
    profile_form = ProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, "Profile updated.")
        return redirect('accounts:profile')
    return render(request, 'accounts/profile_edit.html', {
        'user_form': user_form, 'profile_form': profile_form,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed successfully.")
        return redirect('accounts:profile')
    return render(request, 'accounts/password_change.html', {'form': form})


@login_required
@role_required('SUPER_ADMIN', 'ADMIN')
def user_list(request):
    role = request.GET.get('role', '').strip()
    search = request.GET.get('q', '').strip()

    users = User.objects.filter(is_active=True).exclude(
        role='STUDENT',
        student_profile__roll_number__isnull=True,
    ).exclude(
        role='STUDENT',
        student_profile__roll_number='',
    ).order_by('role', 'first_name')
    if role:
        users = users.filter(role=role)
    if search:
        users = users.filter(
            Q(email__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(phone__icontains=search)
        )

    return render(request, 'accounts/user_list.html', {
        'users': users,
        'roles': User.Role.choices,
        'selected_role': role,
        'search': search,
    })


@role_required('SUPER_ADMIN', 'ADMIN')
@require_http_methods(['POST'])
def block_user(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    duration = request.POST.get('duration', '').strip()
    unit = request.POST.get('unit', '').strip()
    reason = request.POST.get('reason', '').strip()

    if unit == 'permanent':
        blocked_until = None
    else:
        try:
            duration = int(duration)
        except (TypeError, ValueError):
            messages.error(request, "Duration must be a positive whole number.")
            return redirect('accounts:user_list')

        if duration <= 0:
            messages.error(request, "Duration must be a positive whole number.")
            return redirect('accounts:user_list')

        now = timezone.now()
        if unit == 'hours':
            blocked_until = now + timedelta(hours=duration)
        elif unit == 'days':
            blocked_until = now + timedelta(days=duration)
        elif unit == 'weeks':
            blocked_until = now + timedelta(weeks=duration)
        elif unit == 'months':
            blocked_until = now + relativedelta(months=duration)
        elif unit == 'years':
            blocked_until = now + relativedelta(years=duration)
        else:
            messages.error(request, "Select a valid block duration.")
            return redirect('accounts:user_list')

    user.is_blocked = True
    user.blocked_until = blocked_until
    user.block_reason = reason
    user.save(update_fields=['is_blocked', 'blocked_until', 'block_reason'])
    messages.success(request, f"{user.get_full_name()} has been blocked.")
    return redirect('accounts:user_list')


@role_required('SUPER_ADMIN', 'ADMIN')
@require_http_methods(['POST'])
def unblock_user(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    user.is_blocked = False
    user.blocked_until = None
    user.block_reason = ''
    user.save(update_fields=['is_blocked', 'blocked_until', 'block_reason'])
    messages.success(request, f"{user.get_full_name()} has been unblocked.")
    return redirect('accounts:user_list')


@role_required('SUPER_ADMIN', 'ADMIN')
@require_http_methods(['POST'])
def remove_user(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    name = user.get_full_name()
    user.delete()
    messages.success(request, f"{name} has been removed.")
    return redirect('accounts:user_list')


@login_required
def parent_credit_decision(request, credit_id, action):
    from fees.models import ParentCredit

    profile, _ = Profile.objects.get_or_create(user=request.user)
    child = profile.child
    if not child:
        messages.error(request, "No child linked.")
        return redirect('accounts:parent_dashboard')

    credit = get_object_or_404(ParentCredit, pk=credit_id, student=child)

    if credit.status != ParentCredit.Status.PENDING:
        messages.info(request, "Decision already made.")
        return redirect('accounts:parent_fees')

    if action == 'CARRY':
        credit.status = ParentCredit.Status.CARRIED
        messages.success(request, f"✅ Rs. {credit.amount} will be applied to your next invoice.")
    elif action == 'REFUND':
        credit.status = ParentCredit.Status.REFUNDED
        messages.success(request, f"✅ Rs. {credit.amount} marked for refund — admin will process.")
    else:
        messages.error(request, "Invalid action.")
        return redirect('accounts:parent_fees')

    credit.decision_at = timezone.now()
    credit.save()
    return redirect('accounts:parent_fees')


# ============================================================
# PUBLIC LANDING PAGE
# ============================================================
def public_home(request):
    from academics.models import AcademicYear, Class, Section, Subject
    from accounts.models import User
    from notices.models import Notice
    from teachers.models import Teacher

    current_year = AcademicYear.get_current()

    classes = Class.objects.prefetch_related('sections').order_by('order', 'name')
    subjects = Subject.objects.all().order_by('name')
    sections = Section.objects.select_related('class_obj').order_by('class_obj__order', 'name')

    teachers = Teacher.objects.select_related('user').prefetch_related(
        'assigned_classes__subject'
    ).order_by('employee_id')

    total_students = User.objects.filter(role='STUDENT', is_active=True).count()
    total_teachers = teachers.count()

    notices = Notice.objects.filter(
        is_active=True, audience__in=['ALL', 'PARENTS']
    ).order_by('-date_posted')[:5]

    facilities = [
        {'icon': '📚', 'title': 'Digital Library',       'desc': '50+ books with online borrowing & automatic fine calculation.'},
        {'icon': '🎓', 'title': 'Exam & Report Card',    'desc': 'Full exam pipeline — teacher submits → admin approves → students view result.'},
        {'icon': '📅', 'title': 'Auto Timetable',        'desc': 'Greedy constraint algorithm generates clash-free schedules.'},
        {'icon': '📋', 'title': 'Attendance Tracking',   'desc': 'Daily student & teacher attendance with 75% eligibility warning.'},
        {'icon': '💰', 'title': 'Online Fee Payment',    'desc': 'Parents can pay partial/full fees with credit carry-forward.'},
        {'icon': '👨‍👩‍👦', 'title': 'Parent Portal',     'desc': 'Parents track their child’s attendance, grades, fees & homework.'},
        {'icon': '📢', 'title': 'Notice Board',          'desc': 'Role-targeted announcements for teachers, students & parents.'},
        {'icon': '📝', 'title': 'Homework & Tests',      'desc': 'Teachers assign, students view — with due-date tracking.'},
    ]

    context = {
        'current_year': current_year,
        'classes': classes,
        'subjects': subjects,
        'sections': sections,
        'class_count': classes.count(),
        'subject_count': subjects.count(),
        'section_count': sections.count(),
        'teachers': teachers,
        'total_students': total_students,
        'total_teachers': total_teachers,
        'notices': notices,
        'facilities': facilities,
    }
    return render(request, 'accounts/public_home.html', context)
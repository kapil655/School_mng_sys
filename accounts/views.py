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
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from dateutil.relativedelta import relativedelta

from academics.models import AcademicYear, Class, ClassSubject, Subject
from students.models import Student

from .decorators import role_required
from .forms import (
    LoginForm, ProfileForm, RegisterForm, UserForm,
    get_teacher_class_subjects, TeacherForm, StudentForm,
    GradeForm, HomeworkForm, TestForm,
)
from .models import Profile, User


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

                    student, created = Student.objects.get_or_create(
                        user=user,
                        defaults={
                            'section': section,
                            'academic_year': current_year,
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
    from academics.models import AcademicYear, Class, Section, Subject
    from attendance.models import StudentAttendance, TeacherAttendance
    from exams.models import Result
    from students.models import Student
    from teachers.models import ExamMarkSubmission, Teacher

    today = timezone.localdate()
    current_year = AcademicYear.get_current()

    total_students = Student.objects.filter(user__is_active=True).count()
    total_teachers = Teacher.objects.count()
    total_classes = Class.objects.count()
    total_sections = Section.objects.count()
    total_subjects = Subject.objects.count()

    total_parents = User.objects.filter(role='PARENT', is_active=True).count()
    parent_list = Profile.objects.filter(
        user__role='PARENT'
    ).select_related('user', 'child').order_by('user__first_name')

    pending_submissions = ExamMarkSubmission.objects.filter(status='SUBMITTED').count()
    total_published_results = Result.objects.filter(is_published=True).count()

    today_student_att = StudentAttendance.objects.filter(date=today)
    today_teacher_att = TeacherAttendance.objects.filter(date=today)

    context = {
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_classes': total_classes,
        'total_sections': total_sections,
        'total_subjects': total_subjects,
        'total_parents': total_parents,
        'parent_list': parent_list,
        'current_year': current_year,
        'pending_submissions': pending_submissions,
        'total_published_results': total_published_results,
        'recent_submissions': ExamMarkSubmission.objects.filter(
            status='SUBMITTED'
        ).select_related(
            'class_subject__subject', 'class_subject__class_obj',
            'academic_year', 'teacher__user'
        ).order_by('-submitted_at')[:5],
        'today': today,
        'student_present_today': today_student_att.filter(status='P').count(),
        'student_absent_today': today_student_att.filter(status='A').count(),
        'teacher_present_today': today_teacher_att.filter(status='P').count(),
        'teacher_absent_today': today_teacher_att.filter(status='A').count(),
    }
    return render(request, 'dashboards/admin.html', context)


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
    from academics.models import Class

    grades = Class.objects.annotate(
        student_count=Count('sections__students', distinct=True),
        teacher_count=Count('class_subjects__teachers', distinct=True),
    ).prefetch_related(
        'class_subjects__subject',
        'class_subjects__teachers__user',
    ).order_by('order', 'name')
    return render(request, 'accounts/all_grades.html', {'grades': grades})


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def add_grade(request):
    return _admin_form(
        request, GradeForm, 'accounts/grade_form.html', 'accounts:all_grades'
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
def edit_grade(request, pk):
    from academics.models import Class

    grade = get_object_or_404(Class, pk=pk)
    return _admin_form(
        request, GradeForm, 'accounts/grade_form.html',
        'accounts:all_grades', instance=grade,
    )


@role_required('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')
@require_http_methods(['POST'])
def delete_grade(request, pk):
    from academics.models import Class

    grade = get_object_or_404(Class, pk=pk)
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
    return render(request, 'accounts/all_tests.html', {'tests': tests})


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
        'user', 'section__class_obj', 'academic_year'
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
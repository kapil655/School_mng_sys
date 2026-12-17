from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import PermissionDenied
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Count, Q, Avg

from .models import User, Profile
from .forms import LoginForm, RegisterForm, ProfileForm, UserForm
from .decorators import role_required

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
        user = form.save()
        messages.success(request, "Account created successfully! Please log in.")
        return redirect('accounts:login')
        
    return render(request, 'accounts/register.html', {'form': form})


# ============================================================
# MASTER DASHBOARD ROUTER
# ============================================================
@login_required
def dashboard(request):
    """
    Single entry point that routes to role-specific dashboard.
    """
    user = request.user

    # 1. TEACHER
    if user.role == 'TEACHER' and hasattr(user, 'teacher'):
        return _teacher_dashboard(request)
        
    # 2. STUDENT
    if user.role == 'STUDENT' and hasattr(user, 'student_profile'):
        return _student_dashboard(request)

    # 3. PARENT
    if user.role == 'PARENT':
        return parent_dashboard(request)
        
    # 4. ADMIN
    if user.is_superuser or user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL'):
        return _admin_dashboard(request)

    # 5. FALLBACK
    return render(request, 'dashboards/fallback.html', {'user': user})


# ============================================================
# ADMIN DASHBOARD LOGIC
# ============================================================
def _admin_dashboard(request):
    from teachers.models import Teacher, ExamMarkSubmission
    from students.models import Student
    from attendance.models import StudentAttendance, TeacherAttendance
    from academics.models import AcademicYear, Class, Section, Subject
    from exams.models import Result

    today = timezone.localdate()
    current_year = AcademicYear.objects.filter(is_current=True).first()

    total_students = User.objects.filter(role='STUDENT', is_active=True).count()
    total_teachers = Teacher.objects.count()
    total_classes = Class.objects.count()
    total_sections = Section.objects.count()
    total_subjects = Subject.objects.count()

    pending_submissions = ExamMarkSubmission.objects.filter(status='SUBMITTED').count()
    total_published_results = Result.objects.filter(is_published=True).count()

    today_student_att = StudentAttendance.objects.filter(date=today)
    today_teacher_att = TeacherAttendance.objects.filter(date=today)
    
    student_present_today = today_student_att.filter(status='P').count()
    student_absent_today = today_student_att.filter(status='A').count()
    teacher_present_today = today_teacher_att.filter(status='P').count()
    teacher_absent_today = today_teacher_att.filter(status='A').count()

    recent_submissions = ExamMarkSubmission.objects.filter(
        status='SUBMITTED'
    ).select_related(
        'class_subject__subject', 'class_subject__class_obj',
        'academic_year', 'teacher__user'
    ).order_by('-submitted_at')[:5]

    context = {
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_classes': total_classes,
        'total_sections': total_sections,
        'total_subjects': total_subjects,
        'current_year': current_year,
        'pending_submissions': pending_submissions,
        'total_published_results': total_published_results,
        'recent_submissions': recent_submissions,
        'today': today,
        'student_present_today': student_present_today,
        'student_absent_today': student_absent_today,
        'teacher_present_today': teacher_present_today,
        'teacher_absent_today': teacher_absent_today,
    }
    return render(request, 'dashboards/admin.html', context)


# ============================================================
# TEACHER DASHBOARD LOGIC
# ============================================================
def _teacher_dashboard(request):
    from teachers.models import (Teacher, Grade, Feedback, Homework,
                                 Test, ExamMarkSubmission)
    from attendance.models import StudentAttendance, TeacherAttendance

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

    self_attendance_today = TeacherAttendance.objects.filter(
        teacher=teacher, date=today
    ).first()

    my_pending_submissions = ExamMarkSubmission.objects.filter(
        teacher=teacher, status='DRAFT'
    ).count()
    my_rejected_submissions = ExamMarkSubmission.objects.filter(
        teacher=teacher, status='REJECTED'
    ).count()
    my_approved_submissions = ExamMarkSubmission.objects.filter(
        teacher=teacher, status='APPROVED'
    ).count()

    my_homework_count = Homework.objects.filter(teacher=teacher, is_active=True).count()
    my_test_count = Test.objects.filter(teacher=teacher).count()
    my_grades_count = Grade.objects.filter(created_by=teacher).count()
    my_feedback_count = Feedback.objects.filter(teacher=teacher).count()

    today_student_marked = StudentAttendance.objects.filter(
        marked_by=teacher, date=today
    ).count()

    context = {
        'teacher': teacher,
        'today': today,
        'self_attendance_today': self_attendance_today,
        'my_class_subjects': my_class_subjects,
        'my_students_count': my_students_count,
        'my_pending_submissions': my_pending_submissions,
        'my_rejected_submissions': my_rejected_submissions,
        'my_approved_submissions': my_approved_submissions,
        'my_homework_count': my_homework_count,
        'my_test_count': my_test_count,
        'my_grades_count': my_grades_count,
        'my_feedback_count': my_feedback_count,
        'today_student_marked': today_student_marked,
    }
    return render(request, 'dashboards/teacher.html', context)


# ============================================================
# STUDENT DASHBOARD LOGIC
# ============================================================
def _student_dashboard(request):
    from teachers.models import (Grade, Feedback, Homework, Test,
                                 TestMark, ExamMark)
    from attendance.models import StudentAttendance
    from exams.models import Result
    from academics.models import ClassSubject

    user = request.user
    student = user.student_profile
    today = timezone.localdate()

    # subjects for student's class
    if student.section and student.academic_year:
        class_subjects = ClassSubject.objects.filter(
            class_obj=student.section.class_obj,
            academic_year=student.academic_year,
        ).select_related('subject')
    else:
        class_subjects = ClassSubject.objects.none()

    # attendance
    att_qs = StudentAttendance.objects.filter(student=user)
    att_total = att_qs.count()
    att_present = att_qs.filter(status='P').count()
    att_pct = round(att_present / att_total * 100, 1) if att_total else 0
    att_today = att_qs.filter(date=today).first()

    # grades, feedback, homework
    grade_count = Grade.objects.filter(student=user).count()
    feedback_count = Feedback.objects.filter(student=user).count()
    active_homework = Homework.objects.filter(
        class_subject__in=class_subjects, is_active=True
    ).count()

    # tests and marks
    test_count = Test.objects.filter(class_subject__in=class_subjects).count()
    test_mark_count = TestMark.objects.filter(student=user).count()

    # exam results (published only)
    published_results = Result.objects.filter(
        student=user, is_published=True
    ).select_related(
        'submission__class_subject__subject', 'academic_year'
    ).order_by('-created_at')
    result_count = published_results.count()
    avg_pct = published_results.aggregate(avg=Avg('percentage'))['avg'] or 0

    recent_homework = Homework.objects.filter(
        class_subject__in=class_subjects, is_active=True
    ).select_related('class_subject__subject').order_by('-assigned_on')[:3]

    context = {
        'student': student,
        'today': today,
        'att_pct': att_pct,
        'att_total': att_total,
        'att_present': att_present,
        'att_today': att_today,
        'grade_count': grade_count,
        'feedback_count': feedback_count,
        'active_homework': active_homework,
        'test_count': test_count,
        'test_mark_count': test_mark_count,
        'result_count': result_count,
        'avg_pct': round(avg_pct, 1),
        'recent_homework': recent_homework,
        'published_results': published_results[:5],
    }
    return render(request, 'dashboards/student.html', context)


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
        'user_form': user_form, 
        'profile_form': profile_form,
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
    users = User.objects.all()
    return render(request, 'accounts/user_list.html', {'users': users})


def _parent_student(request, student_id):
    profile, _ = request.user.parent_profile.__class__.objects.get_or_create(user=request.user)
    return get_object_or_404(profile.children.select_related(
        'user', 'section__class_obj', 'academic_year'
    ), pk=student_id)


@login_required
def parent_dashboard(request):
    if request.user.role != 'PARENT':
        raise PermissionDenied
    try:
        profile = request.user.parent_profile
    except Exception:
        from .models import ParentProfile
        profile = ParentProfile.objects.create(user=request.user)

    children = profile.children.select_related(
        'user', 'section__class_obj', 'academic_year'
    ).order_by('roll_number')
    return render(request, 'accounts/parent_dashboard.html', {
        'profile': profile,
        'children': children,
    })


@login_required
def parent_child_attendance(request, student_id):
    if request.user.role != 'PARENT':
        raise PermissionDenied
    student = _parent_student(request, student_id)
    from attendance.models import StudentAttendance
    records = StudentAttendance.objects.filter(student=student.user).order_by('-date')[:90]
    total = records.count()
    present = records.filter(status='P').count()
    percentage = round(present / total * 100, 1) if total else 0
    return render(request, 'accounts/parent_child_attendance.html', {
        'student': student, 'records': records, 'percentage': percentage,
    })


@login_required
def parent_child_results(request, student_id):
    if request.user.role != 'PARENT':
        raise PermissionDenied
    student = _parent_student(request, student_id)
    from exams.models import Result
    results = Result.objects.filter(
        student=student.user, is_published=True
    ).select_related(
        'submission__class_subject__subject', 'academic_year'
    ).order_by('-created_at')
    return render(request, 'accounts/parent_child_results.html', {
        'student': student, 'results': results,
    })


@login_required
def parent_child_fees(request, student_id):
    if request.user.role != 'PARENT':
        raise PermissionDenied
    student = _parent_student(request, student_id)
    from fees.models import Invoice
    invoices = Invoice.objects.filter(student=student.user).select_related(
        'fee_structure__category', 'fee_structure__academic_year'
    ).order_by('-created_at')
    return render(request, 'accounts/parent_child_fees.html', {
        'student': student, 'invoices': invoices,
    })


@login_required
def parent_child_homework(request, student_id):
    if request.user.role != 'PARENT':
        raise PermissionDenied
    student = _parent_student(request, student_id)
    from academics.models import ClassSubject
    from teachers.models import Homework
    if not student.section or not student.academic_year:
        homework = Homework.objects.none()
    else:
        subjects = ClassSubject.objects.filter(
            class_obj=student.section.class_obj,
            academic_year=student.academic_year,
        )
        homework = Homework.objects.filter(
            class_subject__in=subjects, is_active=True
        ).select_related('class_subject__subject', 'teacher__user').order_by('-assigned_on')
    return render(request, 'accounts/parent_child_homework.html', {
        'student': student, 'homework': homework,
    })


@login_required
def dashboard(request):
    user = request.user

    if user.role == 'TEACHER' and hasattr(user, 'teacher'):
        return _teacher_dashboard(request)
    if user.role == 'STUDENT' and hasattr(user, 'student_profile'):
        return _student_dashboard(request)
    if user.role == 'PARENT':
        return _parent_dashboard(request)
    if user.is_superuser or user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL'):
        return _admin_dashboard(request)

    return render(request, 'dashboards/fallback.html', {'user': user})


def _parent_dashboard(request):
    """Parent sees their child's data."""
    from students.models import Student
    from attendance.models import StudentAttendance
    from exams.models import Result
    from fees.models import Invoice
    from teachers.models import Homework, Grade
    from academics.models import ClassSubject
    from django.db.models import Avg
    from django.utils import timezone

    user = request.user
    profile = user.profile
    child = profile.child  # 🔗 the linked student

    context = {
        'parent': user,
        'child': child,
    }

    if child and hasattr(child, 'student_profile'):
        student_profile = child.student_profile
        today = timezone.localdate()

        context['student'] = student_profile
        context['today'] = today

        # Attendance
        att = StudentAttendance.objects.filter(student=child)
        total_att = att.count()
        present = att.filter(status='P').count()
        context['att_pct'] = round((present / total_att * 100), 1) if total_att else 0
        context['att_today'] = att.filter(date=today).first()

        # Grades, fees, results
        context['grade_count'] = Grade.objects.filter(student=child).count()
        context['invoice_count'] = Invoice.objects.filter(student=child, status='UNPAID').count()

        published_results = Result.objects.filter(student=child, is_published=True)
        context['result_count'] = published_results.count()
        context['avg_pct'] = round(published_results.aggregate(avg=Avg('percentage'))['avg'] or 0, 1)
        context['published_results'] = published_results[:3]

    return render(request, 'dashboards/parent.html', context)
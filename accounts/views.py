from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Count, Q, Avg

from .models import User, Profile
from .forms import LoginForm, RegisterForm, ProfileForm, UserForm
from .decorators import role_required


# ---------- AUTH ----------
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
        messages.success(request, "Account created! Please log in.")
        return redirect('accounts:login')
    return render(request, 'accounts/register.html', {'form': form})


# ---------- MASTER DASHBOARD ----------
@login_required
def dashboard(request):
    """
    Single entry point that routes to role-specific dashboard.
    """
    user = request.user

    if user.is_superuser or user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL'):
        return _admin_dashboard(request)
    if user.role == 'TEACHER' and hasattr(user, 'teacher'):
        return _teacher_dashboard(request)
    if user.role == 'STUDENT' and hasattr(user, 'student_profile'):
        return _student_dashboard(request)

    # fallback: generic
    return render(request, 'dashboards/fallback.html', {'user': user})


# ============================================================
# ADMIN MASTER DASHBOARD
# ============================================================
def _admin_dashboard(request):
    from teachers.models import (Teacher, ExamMarkSubmission, Grade,
                                 Feedback, Homework, Test)
    from students.models import Student
    from attendance.models import StudentAttendance, TeacherAttendance
    from academics.models import AcademicYear, Class, Section, Subject, ClassSubject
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

    recent_results = Result.objects.select_related(
        'student', 'submission__class_subject__subject'
    ).order_by('-created_at')[:5]

    context = {
        # totals
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_classes': total_classes,
        'total_sections': total_sections,
        'total_subjects': total_subjects,
        'current_year': current_year,
        # exam
        'pending_submissions': pending_submissions,
        'total_published_results': total_published_results,
        'recent_submissions': recent_submissions,
        'recent_results': recent_results,
        # attendance today
        'today': today,
        'student_present_today': student_present_today,
        'student_absent_today': student_absent_today,
        'teacher_present_today': teacher_present_today,
        'teacher_absent_today': teacher_absent_today,
    }
    return render(request, 'dashboards/admin.html', context)


# ============================================================
# TEACHER MASTER DASHBOARD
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
# STUDENT MASTER DASHBOARD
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


# ---------- PROFILE (unchanged) ----------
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
    users = User.objects.all()
    return render(request, 'accounts/user_list.html', {'users': users})



def _teacher_dashboard(request):
    from teachers.models import (Teacher, Grade, Feedback, Homework, Test, ExamMarkSubmission)
    from attendance.models import StudentAttendance, TeacherAttendance
    from accounts.models import User
    from django.utils import timezone

    teacher = request.user.teacher
    today = timezone.localdate()

    # Get assigned classes
    my_class_subjects = teacher.assigned_classes.select_related(
        'class_obj', 'subject', 'academic_year'
    )

    # Calculate stats
    my_students_count = User.objects.filter(
        role='STUDENT',
        is_active=True,
        student_profile__section__class_obj__in=my_class_subjects.values('class_obj'),
    ).distinct().count()

    self_attendance_today = TeacherAttendance.objects.filter(
        teacher=teacher, date=today
    ).first()

    # Submission stats
    my_pending_submissions = ExamMarkSubmission.objects.filter(
        teacher=teacher, status='DRAFT'
    ).count()
    my_rejected_submissions = ExamMarkSubmission.objects.filter(
        teacher=teacher, status='REJECTED'
    ).count()
    my_approved_submissions = ExamMarkSubmission.objects.filter(
        teacher=teacher, status='APPROVED'
    ).count()

    # Content stats
    my_homework_count = Homework.objects.filter(teacher=teacher, is_active=True).count()
    my_test_count = Test.objects.filter(teacher=teacher).count()
    my_grades_count = Grade.objects.filter(created_by=teacher).count()
    my_feedback_count = Feedback.objects.filter(teacher=teacher).count()

    # Attendance marked today by this teacher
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
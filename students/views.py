from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, UpdateView, View

from academics.models import ClassSubject
from teachers.models import (Grade, Feedback, Homework, Test, TestMark, ExamMark)
from .models import Student
from .forms import StudentProfileForm


class StudentRequiredMixin(UserPassesTestMixin):
    """Only logged-in users with a Student profile can access."""
    def test_func(self):
        return self.request.user.is_authenticated and \
               getattr(self.request.user, 'role', '') == 'STUDENT' and \
               hasattr(self.request.user, 'student_profile')

    def handle_no_permission(self):
        messages.error(self.request, "Student access only.")
        return redirect('accounts:dashboard')


def _get_student(request):
    return get_object_or_404(Student, user=request.user)


def _my_class_subjects(request):
    """Subjects mapped to the student's class."""
    s = _get_student(request)
    if not s.section or not s.academic_year:
        return ClassSubject.objects.none()
    return ClassSubject.objects.filter(
        class_obj=s.section.class_obj,
        academic_year=s.academic_year,
    ).select_related('subject', 'academic_year', 'class_obj')


# ---------- DASHBOARD ----------
class DashboardView(LoginRequiredMixin, StudentRequiredMixin, View):
    def get(self, request):
        s = _get_student(request)
        ctx = {
            'student': s,
            'homework_count': Homework.objects.filter(
                class_subject__in=_my_class_subjects(request), is_active=True).count(),
            'test_count': Test.objects.filter(
                class_subject__in=_my_class_subjects(request)).count(),
            'grade_count': Grade.objects.filter(student=request.user).count(),
            'feedback_count': Feedback.objects.filter(student=request.user).count(),
        }
        return render(request, 'students/dashboard.html', ctx)


# ---------- PROFILE ----------
class ProfileView(LoginRequiredMixin, StudentRequiredMixin, DetailView):
    template_name = 'students/profile.html'
    context_object_name = 'student'

    def get_object(self):
        return _get_student(self.request)


class ProfileUpdateView(LoginRequiredMixin, StudentRequiredMixin, UpdateView):
    model = Student
    form_class = StudentProfileForm
    template_name = 'students/profile.html'
    success_url = reverse_lazy('students:profile')

    def get_object(self):
        return _get_student(self.request)

    def form_valid(self, form):
        messages.success(self.request, "Profile updated.")
        return super().form_valid(form)


# ---------- MY CLASS ----------
class MyClassView(LoginRequiredMixin, StudentRequiredMixin, View):
    def get(self, request):
        s = _get_student(request)
        return render(request, 'students/my_class.html', {
            'student': s,
            'section': s.section,
            'academic_year': s.academic_year,
        })


# ---------- MY SUBJECTS ----------
class MySubjectsView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/my_subjects.html'
    context_object_name = 'class_subjects'

    def get_queryset(self):
        return _my_class_subjects(self.request)


# ---------- GRADES ----------
class MyGradesView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/grades.html'
    context_object_name = 'grades'

    def get_queryset(self):
        return Grade.objects.filter(student=self.request.user).select_related(
            'class_subject__subject', 'class_subject__class_obj', 'created_by__user')


# ---------- FEEDBACK ----------
class MyFeedbackView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/feedback.html'
    context_object_name = 'feedbacks'

    def get_queryset(self):
        return Feedback.objects.filter(student=self.request.user).select_related(
            'teacher__user', 'class_subject__subject')


# ---------- HOMEWORK ----------
class MyHomeworkView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/homework_list.html'
    context_object_name = 'homeworks'

    def get_queryset(self):
        return Homework.objects.filter(
            class_subject__in=_my_class_subjects(self.request)
        ).select_related('class_subject__subject', 'teacher__user').order_by('-assigned_on')


class HomeworkDetailView(LoginRequiredMixin, StudentRequiredMixin, DetailView):
    template_name = 'students/homework_detail.html'
    context_object_name = 'homework'

    def get_queryset(self):
        return Homework.objects.filter(
            class_subject__in=_my_class_subjects(self.request)
        ).select_related('class_subject__subject', 'teacher__user')


# ---------- TESTS ----------
class MyTestsView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/test_list.html'
    context_object_name = 'tests'

    def get_queryset(self):
        return Test.objects.filter(
            class_subject__in=_my_class_subjects(self.request)
        ).select_related('class_subject__subject').order_by('-date')


# ---------- TEST MARKS ----------
class MyTestMarksView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/test_marks.html'
    context_object_name = 'marks'

    def get_queryset(self):
        return TestMark.objects.filter(student=self.request.user).select_related(
            'test', 'test__class_subject__subject').order_by('-test__date')


# ---------- EXAM MARKS ----------
class MyExamMarksView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/exam_marks.html'
    context_object_name = 'marks'

    def get_queryset(self):
        # Only show marks from submissions that were SUBMITTED or APPROVED
        return ExamMark.objects.filter(
            student=self.request.user,
            submission__status__in=['SUBMITTED', 'APPROVED'],
        ).select_related(
            'submission__class_subject__subject',
            'submission__exam_name',
        ).order_by('-submission__submitted_at')

class MyExamMarksView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    template_name = 'students/exam_marks.html'
    context_object_name = 'marks'
    model = ExamMark            # ← fallback in case get_queryset errors

    def get_queryset(self):
        return ExamMark.objects.filter(
            student=self.request.user,
            submission__status__in=['SUBMITTED', 'APPROVED'],
        ).select_related(
            'submission__class_subject__subject',
            'submission__academic_year',
        ).order_by('-submission__submitted_at')
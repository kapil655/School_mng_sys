from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, UpdateView, View
from django.db.models import Avg, Q
from django.utils import timezone

from academics.models import Class, ClassSubject, Grade as CurriculumGrade, Section, Subject, TeacherAssignment
from teachers.models import (Grade, Feedback, Homework, Test, TestMark, ExamMark)
from accounts.models import User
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


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in (
            'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'
        ) or self.request.user.is_superuser

    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')


def _get_student(request):
    return get_object_or_404(Student, user=request.user)

def _my_class_subjects(request):
    """Returns all subjects mapped to the student's class."""
    s = _get_student(request)
    if not s.grade_id or not s.section or not s.academic_year:
        return ClassSubject.objects.none()
    
    return ClassSubject.objects.filter(
        class_obj=s.section.class_obj,
        academic_year=s.academic_year,
        subject__grades=s.grade,
    ).filter(
        Q(subject__is_elective=False)
        | Q(subject__is_elective=True, subject__grades__grade_number__gte=9)
    ).select_related('subject', 'academic_year', 'class_obj').order_by('subject__name')


def _student_grade_context(student):
    return {
        'student': student,
        'grade': student.grade,
        'grade_label': (
            f'Grade {student.grade.grade_number}'
            if student.grade_id else 'Grade not assigned'
        ),
    }


class StudentSubjectsView(LoginRequiredMixin, StudentRequiredMixin, View):
    def get(self, request):
        student = _get_student(request)
        subjects = Subject.objects.none()
        if student.grade_id:
            subjects = student.grade.subjects.all()
            if student.grade.grade_number <= 8:
                subjects = subjects.filter(is_elective=False)
        return render(request, 'students/student_subjects.html', {
            **_student_grade_context(student),
            'subjects': subjects.order_by('name'),
        })


class StudentTeachersView(LoginRequiredMixin, StudentRequiredMixin, View):
    def get(self, request):
        student = _get_student(request)
        assignments = TeacherAssignment.objects.none()
        if student.grade_id:
            assignments = TeacherAssignment.objects.filter(
                grade=student.grade
            ).select_related('teacher__user', 'subject').order_by('subject__name')
        return render(request, 'students/student_teachers.html', {
            **_student_grade_context(student),
            'assignments': assignments,
        })


class StudentClassmatesView(LoginRequiredMixin, StudentRequiredMixin, View):
    def get(self, request):
        student = _get_student(request)
        classmates = Student.objects.none()
        if student.grade_id:
            classmates = Student.objects.filter(
                grade=student.grade,
                user__is_active=True,
            ).filter(
                Q(user__is_blocked=False)
                | Q(user__blocked_until__lte=timezone.now())
            ).select_related('user', 'section').order_by(
                'section__name', 'roll_number', 'user__first_name'
            )
        return render(request, 'students/student_classmates.html', {
            **_student_grade_context(student),
            'classmates': classmates,
        })


# ---------- DASHBOARD ----------
class DashboardView(LoginRequiredMixin, StudentRequiredMixin, View):
    def get(self, request):
        s = _get_student(request)
        ctx = {
            'student': s,
            'grade_label': (
                f'Grade {s.grade.grade_number}'
                if s.grade_id else 'Grade not assigned'
            ),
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
        return ExamMark.objects.filter(
            student=self.request.user,
            submission__status__in=['SUBMITTED', 'APPROVED'],
        ).select_related(
            'submission__class_subject__subject',
            'submission__academic_year',
        ).order_by('-submission__submitted_at')


# ---------- ADMIN STUDENT LIST ----------
class AdminStudentListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    template_name = 'students/admin_student_list.html'
    context_object_name = 'students'
    paginate_by = 25

    def get_queryset(self):
        queryset = Student.objects.select_related(
            'user', 'section', 'academic_year', 'grade'
        ).order_by('roll_number')

        search_query = self.request.GET.get('q', '').strip()
        selected_class = self.request.GET.get('class', '').strip()
        selected_section = self.request.GET.get('section', '').strip()
        selected_status = self.request.GET.get('status', '').strip()
        selected_grade = self.request.GET.get('grade', '').strip()

        if search_query:
            queryset = queryset.filter(
                Q(user__first_name__icontains=search_query)
                | Q(user__last_name__icontains=search_query)
                | Q(user__email__icontains=search_query)
                | Q(roll_number__icontains=search_query)
                | Q(guardian_name__icontains=search_query)
            )

        if selected_class.isdigit():
            queryset = queryset.filter(section__class_obj_id=selected_class)
        if selected_section.isdigit():
            queryset = queryset.filter(section_id=selected_section)
        if selected_grade.isdigit():
            queryset = queryset.filter(grade_id=selected_grade)
        if selected_status == 'active':
            queryset = queryset.filter(user__is_active=True)
        elif selected_status == 'inactive':
            queryset = queryset.filter(user__is_active=False)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        request_params = self.request.GET.copy()
        request_params.pop('page', None)

        search_query = self.request.GET.get('q', '').strip()
        selected_class = self.request.GET.get('class', '').strip()
        selected_section = self.request.GET.get('section', '').strip()
        selected_status = self.request.GET.get('status', '').strip()

        context.update({
            'search_query': search_query,
            'selected_class': selected_class,
            'selected_section': selected_section,
            'selected_status': selected_status,
            'selected_grade': selected_grade,
            'classes': Class.objects.all().order_by('order', 'name'),
            'sections': Section.objects.select_related('class_obj').all(),
            'grades': CurriculumGrade.objects.all(),
            'total_count': Student.objects.count(),
            'active_count': Student.objects.filter(user__is_active=True).count(),
            'inactive_count': Student.objects.filter(user__is_active=False).count(),
            'filters_active': bool(
                search_query or selected_class or selected_section or selected_status
            ),
            'querystring': request_params.urlencode(),
        })
        return context

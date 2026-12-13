from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import (ListView, CreateView, UpdateView, DeleteView, DetailView, View)

from academics.models import ClassSubject
from accounts.models import User
from .models import (Teacher, Grade, Feedback, Homework, Test, TestMark,
                     ExamMarkSubmission, ExamMark)
from .forms import (TeacherProfileForm, GradeForm, FeedbackForm, HomeworkForm,
                    TestForm, TestMarkForm, ExamSubmissionForm, ExamMarkForm)


class TeacherRequiredMixin(UserPassesTestMixin):
    """Ensure the logged-in user has a Teacher profile."""
    def test_func(self):
        return self.request.user.is_authenticated and \
               getattr(self.request.user, 'role', '') == 'TEACHER' and \
               hasattr(self.request.user, 'teacher')

    def handle_no_permission(self):
        messages.error(self.request, "Teacher access only.")
        return redirect('accounts:dashboard')


def _get_teacher(request):
    return get_object_or_404(Teacher, user=request.user)


# ---------- DASHBOARD ----------
class DashboardView(LoginRequiredMixin, TeacherRequiredMixin, View):
    def get(self, request):
        t = _get_teacher(request)
        ctx = {
            'teacher': t,
            'students_count': User.objects.filter(role='STUDENT', is_active=True).count(),
            'class_subjects': t.assigned_classes.select_related('class_obj', 'subject'),
            'pending_submissions': t.exam_submissions.filter(status='DRAFT').count(),
            'recent_homework': t.homeworks.all()[:5],
            'recent_feedback': t.feedbacks.all()[:5],
        }
        return render(request, 'teachers/dashboard.html', ctx)


# ---------- STUDENTS (in teacher's classes) ----------
class StudentListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    model = User
    template_name = 'teachers/student_list.html'
    context_object_name = 'students'

    def get_queryset(self):
        # For now: all active students (later filter by class-section through students app)
        return User.objects.filter(role='STUDENT', is_active=True).order_by('first_name')


# ---------- CLASSES ----------
class MyClassListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/my_class_list.html'
    context_object_name = 'class_subjects'

    def get_queryset(self):
        return _get_teacher(self.request).assigned_classes.select_related(
            'class_obj', 'subject', 'academic_year')


# ---------- GRADES ----------
class GradeListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/grade_list.html'
    context_object_name = 'grades'

    def get_queryset(self):
        return Grade.objects.filter(created_by=_get_teacher(self.request)).select_related(
            'student', 'class_subject__subject', 'class_subject__class_obj')


class GradeCreateView(LoginRequiredMixin, TeacherRequiredMixin, CreateView):
    model = Grade
    form_class = GradeForm
    template_name = 'teachers/grade_form.html'
    success_url = reverse_lazy('teachers:grade_list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['class_subject'].queryset = _get_teacher(self.request).assigned_classes.all()
        return form

    def form_valid(self, form):
        form.instance.created_by = _get_teacher(self.request)
        messages.success(self.request, "Grade saved.")
        return super().form_valid(form)


class GradeUpdateView(LoginRequiredMixin, TeacherRequiredMixin, UpdateView):
    model = Grade
    form_class = GradeForm
    template_name = 'teachers/grade_form.html'
    success_url = reverse_lazy('teachers:grade_list')


class GradeDeleteView(LoginRequiredMixin, TeacherRequiredMixin, DeleteView):
    model = Grade
    template_name = 'teachers/confirm_delete.html'
    success_url = reverse_lazy('teachers:grade_list')


# ---------- FEEDBACK ----------
class FeedbackListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/feedback_list.html'
    context_object_name = 'feedbacks'

    def get_queryset(self):
        return _get_teacher(self.request).feedbacks.select_related('student', 'class_subject__subject')


class FeedbackCreateView(LoginRequiredMixin, TeacherRequiredMixin, CreateView):
    model = Feedback
    form_class = FeedbackForm
    template_name = 'teachers/feedback_form.html'
    success_url = reverse_lazy('teachers:feedback_list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['class_subject'].queryset = _get_teacher(self.request).assigned_classes.all()
        return form

    def form_valid(self, form):
        form.instance.teacher = _get_teacher(self.request)
        messages.success(self.request, "Feedback sent.")
        return super().form_valid(form)


class FeedbackDeleteView(LoginRequiredMixin, TeacherRequiredMixin, DeleteView):
    model = Feedback
    template_name = 'teachers/confirm_delete.html'
    success_url = reverse_lazy('teachers:feedback_list')


# ---------- HOMEWORK ----------
class HomeworkListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/homework_list.html'
    context_object_name = 'homeworks'

    def get_queryset(self):
        return _get_teacher(self.request).homeworks.select_related('class_subject__subject')


class HomeworkCreateView(LoginRequiredMixin, TeacherRequiredMixin, CreateView):
    model = Homework
    form_class = HomeworkForm
    template_name = 'teachers/homework_form.html'
    success_url = reverse_lazy('teachers:homework_list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['class_subject'].queryset = _get_teacher(self.request).assigned_classes.all()
        return form

    def form_valid(self, form):
        form.instance.teacher = _get_teacher(self.request)
        homework = form.save()
        from accounts.models import User
        from notifications.services import notify_student_and_parents
        students = User.objects.filter(
            role='STUDENT',
            is_active=True,
            student_profile__section__class_obj=homework.class_subject.class_obj,
        )
        for student in students:
            notify_student_and_parents(
                student,
                "New homework assigned",
                f"{homework.title} - due {homework.due_date}",
                category='HOMEWORK',
            )
        messages.success(self.request, "Homework assigned.")
        return redirect(self.success_url)


class HomeworkUpdateView(LoginRequiredMixin, TeacherRequiredMixin, UpdateView):
    model = Homework
    form_class = HomeworkForm
    template_name = 'teachers/homework_form.html'
    success_url = reverse_lazy('teachers:homework_list')


class HomeworkDeleteView(LoginRequiredMixin, TeacherRequiredMixin, DeleteView):
    model = Homework
    template_name = 'teachers/confirm_delete.html'
    success_url = reverse_lazy('teachers:homework_list')


# ---------- TESTS ----------
class TestListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/test_list.html'
    context_object_name = 'tests'

    def get_queryset(self):
        return _get_teacher(self.request).tests.select_related('class_subject__subject')


class TestCreateView(LoginRequiredMixin, TeacherRequiredMixin, CreateView):
    model = Test
    form_class = TestForm
    template_name = 'teachers/test_form.html'
    success_url = reverse_lazy('teachers:test_list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['class_subject'].queryset = _get_teacher(self.request).assigned_classes.all()
        return form

    def form_valid(self, form):
        form.instance.teacher = _get_teacher(self.request)
        messages.success(self.request, "Test created.")
        return super().form_valid(form)


class TestUpdateView(LoginRequiredMixin, TeacherRequiredMixin, UpdateView):
    model = Test
    form_class = TestForm
    template_name = 'teachers/test_form.html'
    success_url = reverse_lazy('teachers:test_list')


class TestDeleteView(LoginRequiredMixin, TeacherRequiredMixin, DeleteView):
    model = Test
    template_name = 'teachers/confirm_delete.html'
    success_url = reverse_lazy('teachers:test_list')


# ---------- TEST MARKS ----------
class TestMarkListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/test_mark_list.html'
    context_object_name = 'marks'

    def get_queryset(self):
        return TestMark.objects.filter(test__teacher=_get_teacher(self.request)).select_related(
            'student', 'test')


class TestMarkCreateView(LoginRequiredMixin, TeacherRequiredMixin, CreateView):
    model = TestMark
    form_class = TestMarkForm
    template_name = 'teachers/test_mark_form.html'
    success_url = reverse_lazy('teachers:test_mark_list')

    def dispatch(self, request, *args, **kwargs):
        self.test = get_object_or_404(Test, pk=kwargs['test_pk'],
                                      teacher=_get_teacher(request))
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.test = self.test
        messages.success(self.request, "Mark saved.")
        return super().form_valid(form)


# ---------- EXAM SUBMISSIONS ----------
class ExamSubmissionListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'teachers/exam_mark_list.html'
    context_object_name = 'submissions'

    def get_queryset(self):
        return _get_teacher(self.request).exam_submissions.select_related(
            'class_subject__subject', 'academic_year')


class ExamSubmissionCreateView(LoginRequiredMixin, TeacherRequiredMixin, CreateView):
    model = ExamMarkSubmission
    form_class = ExamSubmissionForm
    template_name = 'teachers/exam_mark_form.html'
    success_url = reverse_lazy('teachers:exam_mark_list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['class_subject'].queryset = _get_teacher(self.request).assigned_classes.all()
        return form

    def form_valid(self, form):
        form.instance.teacher = _get_teacher(self.request)
        messages.success(self.request, "Exam submission created (DRAFT). Add marks then submit.")
        return super().form_valid(form)


class ExamSubmissionDetailView(LoginRequiredMixin, TeacherRequiredMixin, DetailView):
    model = ExamMarkSubmission
    template_name = 'teachers/exam_mark_submit.html'
    context_object_name = 'submission'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        sub = self.object

        # Students eligible: all active students — later filter by class via `students` app
        eligible = User.objects.filter(role='STUDENT', is_active=True).order_by('first_name')

        existing = {m.student_id: m for m in sub.marks.all()}
        rows = []
        for s in eligible:
            rows.append({
                'student': s,
                'mark': existing.get(s.id),
            })
        ctx['rows'] = rows
        ctx['can_edit'] = sub.status in ('DRAFT', 'REJECTED')
        return ctx

    def post(self, request, *args, **kwargs):
        sub = self.get_object()
        if sub.status not in ('DRAFT', 'REJECTED'):
            messages.error(request, "This submission is locked.")
            return redirect('teachers:exam_mark_submit', pk=sub.pk)

        action = request.POST.get('action')

        if action == 'save_marks':
            for key, value in request.POST.items():
                if key.startswith('mark_') and value.strip():
                    student_id = key.split('_', 1)[1]
                    if not User.objects.filter(pk=student_id, role='STUDENT').exists():
                        continue
                    absent = request.POST.get(f'absent_{student_id}') == 'on'
                    ExamMark.objects.update_or_create(
                        submission=sub, student_id=student_id,
                        defaults={'marks': 0 if absent else value, 'is_absent': absent},
                    )
            messages.success(request, "Marks saved.")
            return redirect('teachers:exam_mark_submit', pk=sub.pk)

        if action == 'submit':
            if not sub.marks.exists():
                messages.error(request, "Enter at least one mark before submitting.")
                return redirect('teachers:exam_mark_submit', pk=sub.pk)
            sub.status = ExamMarkSubmission.Status.SUBMITTED
            sub.submitted_at = timezone.now()
            sub.save()
            messages.success(request, "Submitted to admin for result generation ✅")
            return redirect('teachers:exam_mark_list')

        return redirect('teachers:exam_mark_submit', pk=sub.pk)
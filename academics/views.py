from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.views.generic import (
    ListView, CreateView, UpdateView, DeleteView, TemplateView, View
)
from django.contrib import messages
from django.db.models import Count
from django.shortcuts import redirect

from .models import AcademicYear, Class, Section, Subject, ClassSubject, TeacherAssignment
from .forms import (
    AcademicYearForm,
    ClassForm,
    SectionForm,
    SubjectForm,
    ClassSubjectForm,
    TeacherAssignmentForm,
)


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in (
            'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'
        ) or self.request.user.is_superuser

    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')


# ============ DASHBOARD ============
class AcademicsDashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'academics/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['total_years']    = AcademicYear.objects.count()
        ctx['total_classes']  = Class.objects.count()
        ctx['total_sections'] = Section.objects.count()
        ctx['total_subjects'] = Subject.objects.count()
        ctx['total_mappings'] = ClassSubject.objects.count()
        ctx['current_year']   = AcademicYear.get_current()
        return ctx


# ============ ACADEMIC YEAR ============
class AcademicYearListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = AcademicYear
    template_name = 'academics/academic_year_list.html'
    context_object_name = 'years'


class AcademicYearCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = AcademicYear
    form_class = AcademicYearForm
    template_name = 'academics/academic_year_form.html'
    success_url = reverse_lazy('academics:academic_year_list')

    def form_valid(self, form):
        messages.success(self.request, "Academic year created.")
        return super().form_valid(form)


class AcademicYearUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = AcademicYear
    form_class = AcademicYearForm
    template_name = 'academics/academic_year_form.html'
    success_url = reverse_lazy('academics:academic_year_list')

    def form_valid(self, form):
        messages.success(self.request, "Academic year updated.")
        return super().form_valid(form)


class AcademicYearDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = AcademicYear
    template_name = 'academics/academic_year_confirm_delete.html'
    success_url = reverse_lazy('academics:academic_year_list')

    def form_valid(self, form):
        messages.success(self.request, "Academic year deleted.")
        return super().form_valid(form)


# ============ CLASS ============
class ClassListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = Class
    template_name = 'academics/class_list.html'
    context_object_name = 'classes'

    def get_queryset(self):
        return Class.objects.annotate(section_count=Count('sections'))


class ClassCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Class
    form_class = ClassForm
    template_name = 'academics/class_form.html'
    success_url = reverse_lazy('academics:class_list')

    def form_valid(self, form):
        messages.success(self.request, "Class created.")
        return super().form_valid(form)


class ClassUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = Class
    form_class = ClassForm
    template_name = 'academics/class_form.html'
    success_url = reverse_lazy('academics:class_list')

    def form_valid(self, form):
        messages.success(self.request, "Class updated.")
        return super().form_valid(form)


class ClassDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Class
    template_name = 'academics/class_confirm_delete.html'
    success_url = reverse_lazy('academics:class_list')

    def form_valid(self, form):
        messages.success(self.request, "Class deleted.")
        return super().form_valid(form)


# ============ SECTION ============
class SectionListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = Section
    template_name = 'academics/section_list.html'
    context_object_name = 'sections'

    def get_queryset(self):
        return Section.objects.select_related('class_obj').order_by('class_obj__order', 'name')


class SectionCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Section
    form_class = SectionForm
    template_name = 'academics/section_form.html'
    success_url = reverse_lazy('academics:section_list')

    def form_valid(self, form):
        messages.success(self.request, "Section created.")
        return super().form_valid(form)


class SectionUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = Section
    form_class = SectionForm
    template_name = 'academics/section_form.html'
    success_url = reverse_lazy('academics:section_list')

    def form_valid(self, form):
        messages.success(self.request, "Section updated.")
        return super().form_valid(form)


class SectionDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Section
    template_name = 'academics/section_confirm_delete.html'
    success_url = reverse_lazy('academics:section_list')

    def form_valid(self, form):
        messages.success(self.request, "Section deleted.")
        return super().form_valid(form)


# ============ SUBJECT ============
class SubjectListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = Subject
    template_name = 'academics/subject_list.html'
    context_object_name = 'subjects'


class SubjectCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Subject
    form_class = SubjectForm
    template_name = 'academics/subject_form.html'
    success_url = reverse_lazy('academics:subject_list')

    def form_valid(self, form):
        messages.success(self.request, "Subject created.")
        return super().form_valid(form)


class SubjectUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = Subject
    form_class = SubjectForm
    template_name = 'academics/subject_form.html'
    success_url = reverse_lazy('academics:subject_list')

    def form_valid(self, form):
        messages.success(self.request, "Subject updated.")
        return super().form_valid(form)


class SubjectDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Subject
    template_name = 'academics/subject_confirm_delete.html'
    success_url = reverse_lazy('academics:subject_list')

    def form_valid(self, form):
        messages.success(self.request, "Subject deleted.")
        return super().form_valid(form)


# ============ CLASS-SUBJECT MAP ============
class ClassSubjectListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = ClassSubject
    template_name = 'academics/class_subject_list.html'
    context_object_name = 'class_subjects'

    def get_queryset(self):
        qs = ClassSubject.objects.select_related('class_obj', 'subject', 'academic_year')
        year = self.request.GET.get('year')
        cls  = self.request.GET.get('class')
        if year:
            qs = qs.filter(academic_year_id=year)
        if cls:
            qs = qs.filter(class_obj_id=cls)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['years'] = AcademicYear.objects.all()
        ctx['classes'] = Class.objects.all()
        ctx['selected_year'] = self.request.GET.get('year', '')
        ctx['selected_class'] = self.request.GET.get('class', '')
        return ctx


class ClassSubjectCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = ClassSubject
    form_class = ClassSubjectForm
    template_name = 'academics/class_subject_form.html'
    success_url = reverse_lazy('academics:class_subject_list')

    def form_valid(self, form):
        messages.success(self.request, "Subject mapped to class.")
        return super().form_valid(form)


class ClassSubjectUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = ClassSubject
    form_class = ClassSubjectForm
    template_name = 'academics/class_subject_form.html'
    success_url = reverse_lazy('academics:class_subject_list')

    def form_valid(self, form):
        messages.success(self.request, "Mapping updated.")
        return super().form_valid(form)


class ClassSubjectDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = ClassSubject
    template_name = 'academics/class_subject_confirm_delete.html'
    success_url = reverse_lazy('academics:class_subject_list')

    def form_valid(self, form):
        messages.success(self.request, "Mapping removed.")
        return super().form_valid(form)

    from django.views.generic import View
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import ClassSubject
from teachers.models import Teacher


class TeacherAssignmentView(LoginRequiredMixin, AdminRequiredMixin, View):
    def get(self, request):
        teachers = Teacher.objects.select_related('user').order_by('user__first_name')
        class_subjects = ClassSubject.objects.select_related(
            'class_obj', 'subject', 'academic_year'
        ).order_by('class_obj__order', 'subject__name')

        return render(request, 'academics/teacher_assignment.html', {
            'teachers': teachers,
            'class_subjects': class_subjects,
        })

    def post(self, request):
        teacher_id = request.POST.get('teacher_id')
        selected_ids = request.POST.getlist('class_subjects')

        teacher = get_object_or_404(Teacher, pk=teacher_id)
        teacher.assigned_classes.set(selected_ids)
        messages.success(request, f"✅ Assigned {len(selected_ids)} subject(s) to {teacher.user.get_full_name()}.")
        return redirect('academics:teacher_assignments')


class GradeTeacherAssignmentListView(
    LoginRequiredMixin, AdminRequiredMixin, ListView
):
    model = TeacherAssignment
    template_name = 'academics/grade_teacher_assignment_list.html'
    context_object_name = 'assignments'

    def get_queryset(self):
        return TeacherAssignment.objects.select_related(
            'teacher__user', 'grade', 'subject'
        )


class GradeTeacherAssignmentCreateView(
    LoginRequiredMixin, AdminRequiredMixin, CreateView
):
    model = TeacherAssignment
    form_class = TeacherAssignmentForm
    template_name = 'academics/grade_teacher_assignment_form.html'
    success_url = reverse_lazy('academics:grade_teacher_assignment_list')

    def form_valid(self, form):
        messages.success(self.request, 'Grade teacher assignment created.')
        return super().form_valid(form)


class GradeTeacherAssignmentUpdateView(
    LoginRequiredMixin, AdminRequiredMixin, UpdateView
):
    model = TeacherAssignment
    form_class = TeacherAssignmentForm
    template_name = 'academics/grade_teacher_assignment_form.html'
    success_url = reverse_lazy('academics:grade_teacher_assignment_list')

    def form_valid(self, form):
        messages.success(self.request, 'Grade teacher assignment updated.')
        return super().form_valid(form)


class GradeTeacherAssignmentDeleteView(
    LoginRequiredMixin, AdminRequiredMixin, DeleteView
):
    model = TeacherAssignment
    template_name = 'academics/grade_teacher_assignment_confirm_delete.html'
    success_url = reverse_lazy('academics:grade_teacher_assignment_list')

    def form_valid(self, form):
        messages.success(self.request, 'Grade teacher assignment removed.')
        return super().form_valid(form)
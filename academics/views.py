from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.contrib import messages

from .models import AcademicYear, Class, Section, Subject, ClassSubject
from .forms import (AcademicYearForm, ClassForm, SectionForm,
                    SubjectForm, ClassSubjectForm)


# ============ ACADEMIC YEAR ============
class AcademicYearListView(LoginRequiredMixin, ListView):
    model = AcademicYear
    template_name = 'academics/academic_year_list.html'
    context_object_name = 'years'


class AcademicYearCreateView(LoginRequiredMixin, CreateView):
    model = AcademicYear
    form_class = AcademicYearForm
    template_name = 'academics/academic_year_form.html'
    success_url = reverse_lazy('academics:academic_year_list')

    def form_valid(self, form):
        messages.success(self.request, "Academic year created.")
        return super().form_valid(form)


class AcademicYearUpdateView(LoginRequiredMixin, UpdateView):
    model = AcademicYear
    form_class = AcademicYearForm
    template_name = 'academics/academic_year_form.html'
    success_url = reverse_lazy('academics:academic_year_list')

    def form_valid(self, form):
        messages.success(self.request, "Academic year updated.")
        return super().form_valid(form)


class AcademicYearDeleteView(LoginRequiredMixin, DeleteView):
    model = AcademicYear
    template_name = 'academics/academic_year_confirm_delete.html'
    success_url = reverse_lazy('academics:academic_year_list')

    def form_valid(self, form):
        messages.success(self.request, "Academic year deleted.")
        return super().form_valid(form)


# ============ CLASS ============
class ClassListView(LoginRequiredMixin, ListView):
    model = Class
    template_name = 'academics/class_list.html'
    context_object_name = 'classes'


class ClassCreateView(LoginRequiredMixin, CreateView):
    model = Class
    form_class = ClassForm
    template_name = 'academics/class_form.html'
    success_url = reverse_lazy('academics:class_list')


class ClassUpdateView(LoginRequiredMixin, UpdateView):
    model = Class
    form_class = ClassForm
    template_name = 'academics/class_form.html'
    success_url = reverse_lazy('academics:class_list')


class ClassDeleteView(LoginRequiredMixin, DeleteView):
    model = Class
    template_name = 'academics/class_confirm_delete.html'
    success_url = reverse_lazy('academics:class_list')


# ============ SECTION ============
class SectionListView(LoginRequiredMixin, ListView):
    model = Section
    template_name = 'academics/section_list.html'
    context_object_name = 'sections'

    def get_queryset(self):
        return super().get_queryset().select_related('class_obj')


class SectionCreateView(LoginRequiredMixin, CreateView):
    model = Section
    form_class = SectionForm
    template_name = 'academics/section_form.html'
    success_url = reverse_lazy('academics:section_list')


class SectionUpdateView(LoginRequiredMixin, UpdateView):
    model = Section
    form_class = SectionForm
    template_name = 'academics/section_form.html'
    success_url = reverse_lazy('academics:section_list')


class SectionDeleteView(LoginRequiredMixin, DeleteView):
    model = Section
    template_name = 'academics/section_confirm_delete.html'
    success_url = reverse_lazy('academics:section_list')


# ============ SUBJECT ============
class SubjectListView(LoginRequiredMixin, ListView):
    model = Subject
    template_name = 'academics/subject_list.html'
    context_object_name = 'subjects'


class SubjectCreateView(LoginRequiredMixin, CreateView):
    model = Subject
    form_class = SubjectForm
    template_name = 'academics/subject_form.html'
    success_url = reverse_lazy('academics:subject_list')


class SubjectUpdateView(LoginRequiredMixin, UpdateView):
    model = Subject
    form_class = SubjectForm
    template_name = 'academics/subject_form.html'
    success_url = reverse_lazy('academics:subject_list')


class SubjectDeleteView(LoginRequiredMixin, DeleteView):
    model = Subject
    template_name = 'academics/subject_confirm_delete.html'
    success_url = reverse_lazy('academics:subject_list')


# ============ CLASS-SUBJECT ============
class ClassSubjectListView(LoginRequiredMixin, ListView):
    model = ClassSubject
    template_name = 'academics/class_subject_list.html'
    context_object_name = 'class_subjects'

    def get_queryset(self):
        return (super().get_queryset()
                .select_related('class_obj', 'subject', 'academic_year'))


class ClassSubjectCreateView(LoginRequiredMixin, CreateView):
    model = ClassSubject
    form_class = ClassSubjectForm
    template_name = 'academics/class_subject_form.html'
    success_url = reverse_lazy('academics:class_subject_list')


class ClassSubjectUpdateView(LoginRequiredMixin, UpdateView):
    model = ClassSubject
    form_class = ClassSubjectForm
    template_name = 'academics/class_subject_form.html'
    success_url = reverse_lazy('academics:class_subject_list')


class ClassSubjectDeleteView(LoginRequiredMixin, DeleteView):
    model = ClassSubject
    template_name = 'academics/class_subject_confirm_delete.html'
    success_url = reverse_lazy('academics:class_subject_list')
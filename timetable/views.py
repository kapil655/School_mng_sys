from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.generic import ListView, CreateView, DeleteView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from .models import Period, TimetableEntry
from .forms import PeriodForm, TimetableEntryForm
from academics.models import AcademicYear, Class, Section


# ============================================================
# PERMISSION MIXINS
# ============================================================
class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL') or self.request.user.is_superuser
    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')


def _current_year():
    """Helper to get the current academic year safely."""
    return AcademicYear.objects.filter(is_current=True).first()


# ============================================================
# ADMIN VIEWS
# ============================================================
class PeriodListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = Period
    template_name = 'timetable/period_list.html'
    context_object_name = 'periods'
    ordering = ['order']


class PeriodCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Period
    form_class = PeriodForm
    template_name = 'timetable/period_form.html'
    success_url = reverse_lazy('timetable:period_list')

    def form_valid(self, form):
        messages.success(self.request, "Period created successfully.")
        return super().form_valid(form)


class PeriodDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Period
    template_name = 'timetable/confirm_delete.html'
    success_url = reverse_lazy('timetable:period_list')

    def form_valid(self, form):
        messages.success(self.request, "Period deleted.")
        return super().form_valid(form)


class TimetableEntryListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = TimetableEntry
    template_name = 'timetable/timetable_list.html'
    context_object_name = 'entries'
    ordering = ['day', 'period__order']

    def get_queryset(self):
        # Only show entries for the current academic year
        year = _current_year()
        if year:
            return TimetableEntry.objects.filter(academic_year=year).select_related(
                'class_obj', 'section', 'period', 'subject', 'teacher__user'
            ).order_by('day', 'period__order')
        return TimetableEntry.objects.none()


class TimetableEntryCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = TimetableEntry
    form_class = TimetableEntryForm
    template_name = 'timetable/timetable_form.html'
    success_url = reverse_lazy('timetable:entry_list')
    
    def form_valid(self, form):
        messages.success(self.request, "Timetable entry added successfully.")
        return super().form_valid(form)


class TimetableEntryDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TimetableEntry
    template_name = 'timetable/confirm_delete.html'
    success_url = reverse_lazy('timetable:entry_list')

    def form_valid(self, form):
        messages.success(self.request, "Timetable entry deleted.")
        return super().form_valid(form)


# ============================================================
# TEACHER VIEW
# ============================================================
class TeacherTimetableView(LoginRequiredMixin, ListView):
    template_name = 'timetable/teacher_timetable.html'
    context_object_name = 'entries'
    
    def get_queryset(self):
        user = self.request.user
        if not hasattr(user, 'teacher'):
            return TimetableEntry.objects.none()
            
        year = _current_year()
        if not year:
            return TimetableEntry.objects.none()

        return TimetableEntry.objects.filter(
            teacher=user.teacher,
            academic_year=year
        ).select_related(
            'section__class_obj', 'period', 'subject'
        ).order_by('day', 'period__order')


# ============================================================
# STUDENT VIEW
# ============================================================
class StudentTimetableView(LoginRequiredMixin, ListView):
    template_name = 'timetable/student_timetable.html'
    context_object_name = 'entries'
    
    def get_queryset(self):
        user = self.request.user
        if not hasattr(user, 'student_profile'):
            return TimetableEntry.objects.none()
            
        section = user.student_profile.section
        if not section:
            return TimetableEntry.objects.none()
            
        year = _current_year()
        if not year:
            return TimetableEntry.objects.none()

        return TimetableEntry.objects.filter(
            section=section,
            academic_year=year
        ).select_related(
            'period', 'subject', 'teacher__user'
        ).order_by('day', 'period__order')
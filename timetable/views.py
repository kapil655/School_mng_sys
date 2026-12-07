from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic import ListView, CreateView, DeleteView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from .models import Period, TimetableEntry
from .forms import PeriodForm, TimetableEntryForm
from academics.models import AcademicYear, Class, Section
from django.db.models import Q

class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL') or self.request.user.is_superuser
    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')

# ADMIN VIEWS
class PeriodListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = Period
    template_name = 'timetable/period_list.html'
    context_object_name = 'periods'

class PeriodCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Period
    form_class = PeriodForm
    template_name = 'timetable/period_form.html'
    success_url = reverse_lazy('timetable:period_list')

class PeriodDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Period
    template_name = 'timetable/confirm_delete.html'
    success_url = reverse_lazy('timetable:period_list')

class TimetableEntryListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = TimetableEntry
    template_name = 'timetable/timetable_list.html'
    context_object_name = 'entries'

class TimetableEntryCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = TimetableEntry
    form_class = TimetableEntryForm
    template_name = 'timetable/timetable_form.html'
    success_url = reverse_lazy('timetable:entry_list')
    
    def form_valid(self, form):
        messages.success(self.request, "Timetable entry added.")
        return super().form_valid(form)

class TimetableEntryDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TimetableEntry
    template_name = 'timetable/confirm_delete.html'
    success_url = reverse_lazy('timetable:entry_list')

# TEACHER VIEW
class TeacherTimetableView(LoginRequiredMixin, ListView):
    template_name = 'timetable/teacher_timetable.html'
    context_object_name = 'entries'
    
    def get_queryset(self):
        try:
            return TimetableEntry.objects.filter(teacher=self.request.user.teacher).select_related('section', 'period', 'subject').order_by('day', 'period__order')
        except:
            return TimetableEntry.objects.none()

# STUDENT VIEW
class StudentTimetableView(LoginRequiredMixin, ListView):
    template_name = 'timetable/student_timetable.html'
    context_object_name = 'entries'
    
    def get_queryset(self):
        try:
            section = self.request.user.student_profile.section
            if section:
                return TimetableEntry.objects.filter(section=section).select_related('period', 'subject', 'teacher').order_by('day', 'period__order')
            return TimetableEntry.objects.none()
        except:
            return TimetableEntry.objects.none()
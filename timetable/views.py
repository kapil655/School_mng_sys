import random
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.generic import ListView, CreateView, DeleteView, View
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

from .models import Period, TimetableEntry
from .forms import PeriodForm, TimetableEntryForm
from academics.models import AcademicYear, Class, Section, ClassSubject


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
    return AcademicYear.objects.filter(is_current=True).first()


# ============================================================
# ADMIN VIEWS — PERIODS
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


# ============================================================
# ADMIN VIEWS — TIMETABLE ENTRIES
# ============================================================
class TimetableEntryListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = TimetableEntry
    template_name = 'timetable/timetable_list.html'
    context_object_name = 'entries'
    ordering = ['day', 'period__order']

    def get_queryset(self):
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
# ✨ AUTO-GENERATOR (Greedy Constraint Satisfaction Algorithm)
# ============================================================
class AutoGenerateTimetableView(LoginRequiredMixin, AdminRequiredMixin, View):
    """
    Automatically generate a timetable for all classes.
    Uses Greedy Constraint Satisfaction:
      - Teacher can't be in 2 places at once.
      - Section can't have 2 subjects at once.
    """

    def get(self, request):
        year = _current_year()
        if not year:
            messages.error(request, "❌ No current academic year. Set one in /academics/years/")
            return redirect('timetable:entry_list')

        periods = list(Period.objects.all())
        if not periods:
            messages.error(request, "❌ No periods defined. Create periods first.")
            return redirect('timetable:period_list')

        days = ['MON', 'TUE', 'WED', 'THU', 'FRI']

        # 1. Clear existing timetable for this year
        TimetableEntry.objects.filter(academic_year=year).delete()

        # 2. Fetch all subjects that need scheduling
        class_subjects = list(
            ClassSubject.objects.filter(academic_year=year).select_related(
                'class_obj', 'subject'
            ).prefetch_related('teachers')
        )

        if not class_subjects:
            messages.error(request, "❌ No Class-Subject mappings found for this year.")
            return redirect('timetable:entry_list')

        # 3. Build the "busy" matrix
        teacher_busy = {d: {p.id: None for p in periods} for d in days}
        section_busy = {d: {p.id: None for p in periods} for d in days}

        scheduled = 0
        skipped = 0
        sections_cache = {}

        # 4. Loop through each ClassSubject and try to place it
        for cs in class_subjects:
            teacher = cs.teachers.first()
            if not teacher:
                skipped += 1
                continue

            if cs.class_obj_id not in sections_cache:
                sections_cache[cs.class_obj_id] = Section.objects.filter(
                    class_obj=cs.class_obj
                ).first()
            section = sections_cache[cs.class_obj_id]

            if not section:
                skipped += 1
                continue

            shuffled_days = days.copy()
            random.shuffle(shuffled_days)
            shuffled_periods = periods.copy()
            random.shuffle(shuffled_periods)

            placed = False
            for day in shuffled_days:
                if placed:
                    break
                for period in shuffled_periods:
                    if (teacher_busy[day][period.id] is None and
                            section_busy[day][period.id] is None):

                        TimetableEntry.objects.create(
                            academic_year=year,
                            class_obj=cs.class_obj,
                            section=section,
                            day=day,
                            period=period,
                            subject=cs.subject,
                            teacher=teacher,
                        )

                        teacher_busy[day][period.id] = teacher.id
                        section_busy[day][period.id] = section.id

                        scheduled += 1
                        placed = True
                        break

            if not placed:
                skipped += 1

        messages.success(
            request,
            f"🎉 Auto-generated {scheduled} timetable entries! "
            f"({skipped} could not be placed — check teacher assignments or add more periods)"
        )
        return redirect('timetable:entry_list')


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
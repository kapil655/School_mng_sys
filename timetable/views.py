import random
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.generic import ListView, CreateView, DeleteView, View
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.utils import timezone

from .models import Period, TimetableEntry
from .forms import PeriodForm
from academics.models import AcademicYear, Section, ClassSubject


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL') or self.request.user.is_superuser
    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')


def _current_year():
    return AcademicYear.objects.filter(is_current=True).first()


# ============================================================
# PERIOD VIEWS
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
        period = form.save(commit=False)
        
        # Ensure current year is set if not provided
        if not period.academic_year:
            period.academic_year = _current_year()
        
        period.save()
        
        # Create TimetableEntry for this period's day
        if period.subject and period.teacher and period.class_obj and period.section:
            TimetableEntry.objects.create(
                academic_year=period.academic_year,
                class_obj=period.class_obj,
                section=period.section,
                day=period.day,
                period=period,
                subject=period.subject,
                teacher=period.teacher,
            )
        
        # 🚨 Send one-time notification to the teacher
        if period.teacher and not period.is_notified:
            self._notify_teacher(period)
            period.is_notified = True
            period.save()

        messages.success(self.request, f"Period '{period.name}' created and teacher notified!")
        return redirect(self.success_url)

    def _notify_teacher(self, period):
        """Send a one-time notification to the assigned teacher."""
        try:
            from notifications.models import Notification
            from accounts.models import User
            
            teacher_user = period.teacher.user
            Notification.objects.create(
                user=teacher_user,
                title=f"📅 New Class Scheduled",
                message=f"You have been assigned to teach {period.subject.name} "
                        f"for {period.class_obj.name} - {period.section.name} "
                        f"on {period.get_day_display()} at {period.start_time.strftime('%H:%M')}.",
                notification_type='CLASS_SCHEDULE',
                is_read=False,
            )
        except Exception as e:
            # Notifications app may not exist yet — fail gracefully
            pass


class PeriodDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Period
    template_name = 'timetable/confirm_delete.html'
    success_url = reverse_lazy('timetable:period_list')

    def form_valid(self, form):
        messages.success(self.request, "Period deleted.")
        return super().form_valid(form)


# ============================================================
# TIMETABLE ENTRY VIEWS
# ============================================================
class TimetableEntryListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = TimetableEntry
    template_name = 'timetable/timetable_list.html'
    context_object_name = 'entries'

    def get_queryset(self):
        year = _current_year()
        if year:
            return TimetableEntry.objects.filter(academic_year=year).select_related(
                'class_obj', 'section', 'period', 'subject', 'teacher__user'
            ).order_by('day', 'period__order')
        return TimetableEntry.objects.none()


class TimetableEntryDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TimetableEntry
    template_name = 'timetable/confirm_delete.html'
    success_url = reverse_lazy('timetable:entry_list')

    def form_valid(self, form):
        messages.success(self.request, "Timetable entry deleted.")
        return super().form_valid(form)


# ============================================================
# TEACHER & STUDENT VIEWS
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
            teacher=user.teacher, academic_year=year
        ).select_related('section__class_obj', 'period', 'subject').order_by('day', 'period__order')


class StudentTimetableView(LoginRequiredMixin, ListView):
    template_name = 'timetable/student_timetable.html'
    context_object_name = 'entries'

    def get_queryset(self):
        user = self.request.user
        if not hasattr(user, 'student_profile') or not user.student_profile.section:
            return TimetableEntry.objects.none()
        year = _current_year()
        if not year:
            return TimetableEntry.objects.none()
        return TimetableEntry.objects.filter(
            section=user.student_profile.section, academic_year=year
        ).select_related('period', 'subject', 'teacher__user').order_by('day', 'period__order')


# ============================================================
# ✨ AUTO-GENERATOR (Algorithm)
# ============================================================
class AutoGenerateTimetableView(LoginRequiredMixin, AdminRequiredMixin, View):
    def get(self, request):
        year = _current_year()
        if not year:
            messages.error(request, "❌ No current academic year.")
            return redirect('timetable:entry_list')
        
        periods = list(Period.objects.all())
        if not periods:
            messages.error(request, "❌ No periods defined.")
            return redirect('timetable:period_list')
        
        days = ['MON', 'TUE', 'WED', 'THU', 'FRI']
        TimetableEntry.objects.filter(academic_year=year).delete()
        
        class_subjects = list(ClassSubject.objects.filter(academic_year=year).select_related(
            'class_obj', 'subject').prefetch_related('teachers'))
        
        if not class_subjects:
            messages.error(request, "❌ No Class-Subject mappings.")
            return redirect('timetable:entry_list')
        
        teacher_busy = {d: {p.id: None for p in periods} for d in days}
        section_busy = {d: {p.id: None for p in periods} for d in days}
        scheduled = 0
        skipped = 0
        sections_cache = {}
        
        for cs in class_subjects:
            teacher = cs.teachers.first()
            if not teacher:
                skipped += 1
                continue
            
            if cs.class_obj_id not in sections_cache:
                sections_cache[cs.class_obj_id] = Section.objects.filter(class_obj=cs.class_obj).first()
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
                    if teacher_busy[day][period.id] is None and section_busy[day][period.id] is None:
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
        
        messages.success(request, f"🎉 Auto-generated {scheduled} entries! ({skipped} skipped)")
        return redirect('timetable:entry_list')
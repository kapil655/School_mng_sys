from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.generic import View, ListView, TemplateView
from django.db.models import Count, Q, Avg

from academics.models import AcademicYear, Section
from teachers.models import Teacher
from accounts.models import User
from .models import StudentAttendance, TeacherAttendance
from .forms import TakeAttendanceForm, TeacherSelfAttendanceForm


# ---------- Mixins ----------
class TeacherRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and \
               getattr(self.request.user, 'role', '') == 'TEACHER' and \
               hasattr(self.request.user, 'teacher')
    def handle_no_permission(self):
        messages.error(self.request, "Teacher access only.")
        return redirect('accounts:dashboard')


class StudentRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and \
               getattr(self.request.user, 'role', '') == 'STUDENT' and \
               hasattr(self.request.user, 'student_profile')
    def handle_no_permission(self):
        messages.error(self.request, "Student access only.")
        return redirect('accounts:dashboard')


def _current_year():
    return AcademicYear.objects.filter(is_current=True).first()


# ---------- DASHBOARD (role-aware) ----------
class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'attendance/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        today = timezone.localdate()
        year = _current_year()
        ctx['today'] = today
        ctx['role'] = getattr(user, 'role', '')

        if user.role == 'TEACHER' and hasattr(user, 'teacher'):
            teacher = user.teacher
            ctx['self_marked_today'] = TeacherAttendance.objects.filter(
                teacher=teacher, date=today).exists()
            ctx['my_class_sections'] = Section.objects.filter(
                class_obj__in=teacher.assigned_classes.values('class_obj')
            ).distinct()
            ctx['recent_marked'] = StudentAttendance.objects.filter(
                marked_by=teacher).order_by('-date')[:10]

        if user.role == 'STUDENT' and hasattr(user, 'student_profile'):
            student = user.student_profile
            total = StudentAttendance.objects.filter(student=user).count()
            present = StudentAttendance.objects.filter(student=user, status='P').count()
            pct = (present / total * 100) if total else 0
            ctx['attendance_pct'] = round(pct, 1)
            ctx['total_days'] = total
            ctx['present_days'] = present
            ctx['recent'] = StudentAttendance.objects.filter(student=user).order_by('-date')[:5]

        if user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL'):
            ctx['today_student_marked'] = StudentAttendance.objects.filter(date=today).count()
            ctx['today_teacher_marked'] = TeacherAttendance.objects.filter(date=today).count()
            ctx['total_students'] = User.objects.filter(role='STUDENT', is_active=True).count()
            ctx['total_teachers'] = Teacher.objects.count()

        return ctx


# ============================================================
# TEACHER — take student attendance
# ============================================================
class TakeStudentAttendanceView(LoginRequiredMixin, TeacherRequiredMixin, View):
    template_name = 'attendance/student_attendance_take.html'

    def get(self, request):
        form = TakeAttendanceForm(request.GET or None)
        section_id = request.GET.get('section')
        date_str = request.GET.get('date')
        rows = []

        if section_id and date_str:
            section = get_object_or_404(Section, pk=section_id)
            try:
                date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                messages.error(request, "Invalid date.")
                date = timezone.localdate()

            if date > timezone.localdate():
                messages.error(request, "Cannot mark attendance for a future date.")
                date = timezone.localdate()

            students = User.objects.filter(
                role='STUDENT', is_active=True,
                student_profile__section=section,
            ).order_by('first_name')

            existing = {
                a.student_id: a for a in StudentAttendance.objects.filter(
                    student__in=students, date=date)
            }

            for s in students:
                a = existing.get(s.id)
                rows.append({
                    'student': s,
                    'status': a.status if a else 'P',
                    'remarks': a.remarks if a else '',
                    'attendance_id': a.id if a else None,
                })

        return render(request, self.template_name, {
            'form': form,
            'rows': rows,
            'selected_section': section_id,
            'selected_date': date_str,
        })

    def post(self, request):
        section_id = request.POST.get('section')
        date_str = request.POST.get('date')
        if not section_id or not date_str:
            messages.error(request, "Section and date are required.")
            return redirect('attendance:take_student')

        section = get_object_or_404(Section, pk=section_id)
        try:
            date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, "Invalid date.")
            return redirect('attendance:take_student')

        year = _current_year()
        if not year:
            messages.error(request, "No current academic year set. Contact admin.")
            return redirect('attendance:take_student')

        teacher = request.user.teacher
        count = 0
        for key, value in request.POST.items():
            if not key.startswith('status_'):
                continue
            student_id = key.split('_', 1)[1]
            if not User.objects.filter(pk=student_id, role='STUDENT').exists():
                continue
            remarks = request.POST.get(f'remarks_{student_id}', '').strip()
            StudentAttendance.objects.update_or_create(
                student_id=student_id, date=date,
                defaults={
                    'section': section,
                    'academic_year': year,
                    'status': value,
                    'remarks': remarks,
                    'marked_by': teacher,
                },
            )
            count += 1

        messages.success(request, f"Attendance saved for {count} student(s) on {date}.")
        return redirect(f"/attendance/take/?section={section_id}&date={date_str}")


# ============================================================
# TEACHER/ADMIN — student attendance history
# ============================================================
class StudentAttendanceListView(LoginRequiredMixin, ListView):
    template_name = 'attendance/student_attendance_list.html'
    context_object_name = 'records'
    paginate_by = 50

    def dispatch(self, request, *args, **kwargs):
        if getattr(request.user, 'role', '') not in ('TEACHER', 'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'):
            messages.error(request, "Access denied.")
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = StudentAttendance.objects.select_related(
            'student', 'section__class_obj', 'marked_by__user', 'academic_year'
        ).order_by('-date', 'student__first_name')

        date = self.request.GET.get('date')
        section = self.request.GET.get('section')
        status = self.request.GET.get('status')

        if date:
            qs = qs.filter(date=date)
        if section:
            qs = qs.filter(section_id=section)
        if status:
            qs = qs.filter(status=status)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['sections'] = Section.objects.select_related('class_obj')
        ctx['statuses'] = StudentAttendance.Status.choices
        ctx['selected'] = {
            'date':   self.request.GET.get('date', ''),
            'section': self.request.GET.get('section', ''),
            'status': self.request.GET.get('status', ''),
        }
        return ctx


# ============================================================
# TEACHER — self attendance
# ============================================================
class TeacherSelfAttendanceView(LoginRequiredMixin, TeacherRequiredMixin, View):
    template_name = 'attendance/teacher_self_attendance.html'

    def get(self, request):
        teacher = request.user.teacher
        today = timezone.localdate()
        today_record = TeacherAttendance.objects.filter(teacher=teacher, date=today).first()
        recent = TeacherAttendance.objects.filter(teacher=teacher).order_by('-date')[:15]
        return render(request, self.template_name, {
            'teacher': teacher,
            'today': today,
            'today_record': today_record,
            'recent': recent,
            'form': TeacherSelfAttendanceForm(teacher=teacher),
        })

    def post(self, request):
        teacher = request.user.teacher
        form = TeacherSelfAttendanceForm(request.POST, teacher=teacher)
        if form.is_valid():
            record = form.save(commit=False)
            existing = TeacherAttendance.objects.filter(
                teacher=teacher, date=record.date).first()
            if existing:
                existing.status = record.status
                existing.remarks = record.remarks
                existing.save()
                messages.success(request, f"Updated attendance for {record.date}.")
            else:
                record.save()
                messages.success(request, f"Attendance marked for {record.date}.")
            return redirect('attendance:teacher_self')
        return render(request, self.template_name, {
            'teacher': teacher,
            'today': timezone.localdate(),
            'form': form,
            'today_record': TeacherAttendance.objects.filter(teacher=teacher, date=timezone.localdate()).first(),
            'recent': TeacherAttendance.objects.filter(teacher=teacher).order_by('-date')[:15],
        })


# ============================================================
# ADMIN — all teacher attendance
# ============================================================
class TeacherAttendanceListView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    template_name = 'attendance/teacher_attendance_list.html'
    context_object_name = 'records'
    paginate_by = 50

    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL')

    def get_queryset(self):
        qs = TeacherAttendance.objects.select_related('teacher__user').order_by('-date', 'teacher__user__first_name')
        date = self.request.GET.get('date')
        if date:
            qs = qs.filter(date=date)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_date'] = self.request.GET.get('date', '')
        return ctx


# ============================================================
# STUDENT — own attendance only
# ============================================================
class MyAttendanceView(LoginRequiredMixin, StudentRequiredMixin, View):
    template_name = 'attendance/my_attendance.html'

    def get(self, request):
        user = request.user
        records = StudentAttendance.objects.filter(student=user).select_related(
            'section__class_obj', 'academic_year').order_by('-date')

        total = records.count()
        present = records.filter(status='P').count()
        absent = records.filter(status='A').count()
        late = records.filter(status='L').count()
        leave = records.filter(status='LVE').count()
        pct = (present / total * 100) if total else 0

        return render(request, self.template_name, {
            'records': records[:100],     # cap display to 100 recent
            'total': total,
            'present': present,
            'absent': absent,
            'late': late,
            'leave': leave,
            'pct': round(pct, 1),
        })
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


# ============================================================
# Mixins
# ============================================================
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


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in (
            'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'
        ) or self.request.user.is_superuser

    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')


def _current_year():
    return AcademicYear.get_current()


# ============================================================
# DASHBOARD
# ============================================================
class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'attendance/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        today = timezone.localdate()
        ctx['today'] = today
        ctx['role'] = getattr(user, 'role', '')

        if user.role == 'STUDENT' and hasattr(user, 'student_profile'):
            records = StudentAttendance.objects.filter(student=user)
            total = records.count()
            present = records.filter(status='P').count()
            pct = (present / total * 100) if total else 0
            ctx['my_total'] = total
            ctx['my_present'] = present
            ctx['my_pct'] = round(pct, 1)
            ctx['recent'] = records.order_by('-date')[:5]

        elif user.role == 'TEACHER' and hasattr(user, 'teacher'):
            teacher = user.teacher
            records = TeacherAttendance.objects.filter(teacher=teacher)
            total = records.count()
            present = records.filter(status='P').count()
            pct = (present / total * 100) if total else 0
            ctx['my_total'] = total
            ctx['my_present'] = present
            ctx['my_pct'] = round(pct, 1)
            ctx['self_marked_today'] = records.filter(date=today).exists()
            ctx['recent'] = records.order_by('-date')[:5]

        elif user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL') or user.is_superuser:
            ctx['today_student_marked'] = StudentAttendance.objects.filter(date=today).count()
            ctx['today_teacher_marked'] = TeacherAttendance.objects.filter(date=today).count()

            students_qs = User.objects.filter(role='STUDENT', is_active=True)
            student_list = []
            for s in students_qs:
                s_records = StudentAttendance.objects.filter(student=s)
                s_total = s_records.count()
                s_present = s_records.filter(status='P').count()
                s_pct = (s_present / s_total * 100) if s_total else 0
                student_list.append({
                    'user': s, 'total': s_total, 'present': s_present,
                    'pct': round(s_pct, 1)
                })
            ctx['admin_student_list'] = student_list

            teachers_qs = Teacher.objects.select_related('user').all()
            teacher_list = []
            for t in teachers_qs:
                t_records = TeacherAttendance.objects.filter(teacher=t)
                t_total = t_records.count()
                t_present = t_records.filter(status='P').count()
                t_pct = (t_present / t_total * 100) if t_total else 0
                teacher_list.append({
                    'teacher': t, 'total': t_total, 'present': t_present,
                    'pct': round(t_pct, 1)
                })
            ctx['admin_teacher_list'] = teacher_list

        return ctx


# ============================================================
# TEACHER — TAKE STUDENT ATTENDANCE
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
            student = User.objects.filter(pk=student_id).first()
            if student:
                from notifications.services import notify_student_and_parents
                notify_student_and_parents(
                    student,
                    "Attendance updated",
                    f"Attendance for {date}: {dict(StudentAttendance.Status.choices).get(value, value)}",
                    category='ATTENDANCE',
                    url='/attendance/my-attendance/',
                )
            count += 1

        messages.success(request, f"Attendance saved for {count} student(s) on {date}.")
        return redirect(f"/attendance/take/?section={section_id}&date={date_str}")


# ============================================================
# TEACHER — SELF ATTENDANCE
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
            'today_record': TeacherAttendance.objects.filter(
                teacher=teacher, date=timezone.localdate()).first(),
            'recent': TeacherAttendance.objects.filter(teacher=teacher).order_by('-date')[:15],
        })


# ============================================================
# STUDENT ATTENDANCE LIST (admin/teacher view)
# ============================================================
class StudentAttendanceListView(LoginRequiredMixin, View):
    template_name = 'attendance/student_attendance_list.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)

        if getattr(request.user, 'role', '') not in (
            'TEACHER', 'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'
        ) and not request.user.is_superuser:
            messages.error(request, "Access denied.")
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        date_str = request.GET.get('date') or str(timezone.localdate())
        section_id = request.GET.get('section') or ''

        try:
            date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            date = timezone.localdate()

        year = _current_year()
        sections = Section.objects.select_related('class_obj').order_by(
            'class_obj__order', 'name'
        )

        students_qs = User.objects.filter(
            role='STUDENT', is_active=True,
            student_profile__isnull=False,
        ).select_related('student_profile__section__class_obj').order_by(
            'first_name', 'last_name'
        )
        if section_id:
            students_qs = students_qs.filter(student_profile__section_id=section_id)

        existing = {
            a.student_id: a
            for a in StudentAttendance.objects.filter(date=date, student__in=students_qs)
        }

        rows = [
            {
                'student': s,
                'section': getattr(s.student_profile, 'section', None),
                'status': existing[s.id].status if s.id in existing else 'P',
                'remarks': existing[s.id].remarks if s.id in existing else '',
                'attendance_id': existing[s.id].id if s.id in existing else None,
            }
            for s in students_qs
        ]

        return render(request, self.template_name, {
            'rows': rows,
            'selected_date': date_str,
            'selected_section': section_id,
            'sections': sections,
            'statuses': StudentAttendance.Status.choices,
            'year': year,
        })

    def post(self, request):
        date_str = request.POST.get('date')
        section_id = request.POST.get('section', '')
        if not date_str:
            messages.error(request, "Date is required.")
            return redirect('attendance:student_list')

        try:
            date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, "Invalid date.")
            return redirect('attendance:student_list')

        year = _current_year()
        if not year:
            messages.error(request, "No current academic year. Contact admin.")
            return redirect('attendance:student_list')

        count = 0
        for key, value in request.POST.items():
            if not key.startswith('status_'):
                continue
            student_id = key.split('_', 1)[1]
            student = User.objects.filter(
                pk=student_id, role='STUDENT'
            ).select_related('student_profile').first()
            if not student or not getattr(student, 'student_profile', None):
                continue
            section = student.student_profile.section
            if not section:
                continue

            remarks = request.POST.get(f'remarks_{student_id}', '').strip()
            StudentAttendance.objects.update_or_create(
                student=student, date=date,
                defaults={
                    'section': section,
                    'academic_year': year,
                    'status': value,
                    'remarks': remarks,
                    'marked_by': getattr(request.user, 'teacher', None),
                },
            )
            count += 1

        messages.success(request, f"Attendance saved for {count} student(s) on {date}.")
        url = f"/attendance/students/?date={date_str}"
        if section_id:
            url += f"&section={section_id}"
        return redirect(url)


# ============================================================
# ADMIN — TEACHER ATTENDANCE GRID
# ============================================================
class TeacherAttendanceListView(LoginRequiredMixin, AdminRequiredMixin, View):
    template_name = 'attendance/teacher_attendance_list.html'

    def get(self, request):
        date_str = request.GET.get('date') or str(timezone.localdate())
        try:
            date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            date = timezone.localdate()

        teachers = Teacher.objects.select_related('user').order_by('user__first_name')
        existing = {
            a.teacher_id: a for a in TeacherAttendance.objects.filter(date=date)
        }

        rows = [
            {
                'teacher': t,
                'status': existing[t.id].status if t.id in existing else 'P',
                'remarks': existing[t.id].remarks if t.id in existing else '',
                'attendance_id': existing[t.id].id if t.id in existing else None,
            }
            for t in teachers
        ]

        return render(request, self.template_name, {
            'rows': rows,
            'selected_date': date_str,
            'statuses': TeacherAttendance.Status.choices,
        })

    def post(self, request):
        date_str = request.POST.get('date')
        if not date_str:
            messages.error(request, "Date is required.")
            return redirect('attendance:teacher_list')

        try:
            date = timezone.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, "Invalid date.")
            return redirect('attendance:teacher_list')

        count = 0
        for key, value in request.POST.items():
            if not key.startswith('status_'):
                continue
            teacher_id = key.split('_', 1)[1]
            if not Teacher.objects.filter(pk=teacher_id).exists():
                continue
            remarks = request.POST.get(f'remarks_{teacher_id}', '').strip()
            TeacherAttendance.objects.update_or_create(
                teacher_id=teacher_id, date=date,
                defaults={'status': value, 'remarks': remarks},
            )
            count += 1

        messages.success(request, f"Attendance saved for {count} teacher(s) on {date}.")
        return redirect(f"/attendance/teachers/?date={date_str}")


# ============================================================
# STUDENT — MY ATTENDANCE (READ-ONLY)
# ============================================================
class MyAttendanceView(LoginRequiredMixin, StudentRequiredMixin, View):
    template_name = 'attendance/my_attendance.html'

    def get(self, request):
        user = request.user
        records = StudentAttendance.objects.filter(student=user).select_related(
            'section__class_obj', 'academic_year'
        ).order_by('-date')

        total = records.count()
        present = records.filter(status='P').count()
        absent = records.filter(status='A').count()
        late = records.filter(status='L').count()
        leave = records.filter(status='LVE').count()
        pct = round((present / total * 100) if total else 0, 1)

        # Debug print — watch your runserver terminal
        print(f"🔍 MyAttendanceView: {user.email} → {total} records, {present} present, {pct}%")

        return render(request, self.template_name, {
            'records': records,
            'total': total,
            'present': present,
            'absent': absent,
            'late': late,
            'leave': leave,
            'pct': pct,
        })
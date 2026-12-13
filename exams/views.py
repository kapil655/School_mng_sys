from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.generic import View, ListView, DetailView

from academics.models import AcademicYear
from teachers.models import ExamMarkSubmission, Teacher
from accounts.models import User
from .models import Result
from .forms import ResultFilterForm, RejectForm


# ---------- Mixins ----------
class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in (
            'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'
        ) or self.request.user.is_superuser
    def handle_no_permission(self):
        messages.error(self.request, "Admin access only.")
        return redirect('accounts:dashboard')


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


# ============================================================
# ADMIN — dashboard
# ============================================================
class AdminDashboardView(LoginRequiredMixin, AdminRequiredMixin, View):
    def get(self, request):
        pending = ExamMarkSubmission.objects.filter(status='SUBMITTED').count()
        approved = ExamMarkSubmission.objects.filter(status='APPROVED').count()
        rejected = ExamMarkSubmission.objects.filter(status='REJECTED').count()
        published = Result.objects.filter(is_published=True).count()

        return render(request, 'exams/admin_dashboard.html', {
            'pending': pending,
            'approved': approved,
            'rejected': rejected,
            'published': published,
            'recent_pending': ExamMarkSubmission.objects.filter(
                status='SUBMITTED'
            ).select_related('class_subject__subject', 'class_subject__class_obj',
                             'academic_year', 'teacher__user')[:10],
        })


# ============================================================
# ADMIN — list submissions
# ============================================================
class SubmissionListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    template_name = 'exams/submission_list.html'
    context_object_name = 'submissions'
    paginate_by = 30

    def get_queryset(self):
        qs = ExamMarkSubmission.objects.select_related(
            'class_subject__subject', 'class_subject__class_obj',
            'academic_year', 'teacher__user'
        ).order_by('-created_at')

        status = self.request.GET.get('status')
        year = self.request.GET.get('year')

        if status:
            qs = qs.filter(status=status)
        if year:
            qs = qs.filter(academic_year_id=year)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['years'] = AcademicYear.objects.all()
        ctx['statuses'] = ExamMarkSubmission.Status.choices
        ctx['selected'] = {
            'status': self.request.GET.get('status', ''),
            'year': self.request.GET.get('year', ''),
        }
        return ctx


# ============================================================
# ADMIN — review a submission
# ============================================================
class SubmissionDetailView(LoginRequiredMixin, AdminRequiredMixin, DetailView):
    model = ExamMarkSubmission
    template_name = 'exams/submission_detail.html'
    context_object_name = 'submission'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        sub = self.object
        ctx['marks'] = sub.marks.select_related('student').order_by('student__first_name')
        ctx['reject_form'] = RejectForm()
        ctx['can_approve'] = sub.status in ('SUBMITTED', 'REJECTED')
        return ctx


# ============================================================
# ADMIN — approve submission → generates Results
# ============================================================
class ApproveSubmissionView(LoginRequiredMixin, AdminRequiredMixin, View):
    def post(self, request, pk):
        sub = get_object_or_404(ExamMarkSubmission, pk=pk)

        if sub.status not in ('SUBMITTED', 'REJECTED'):
            messages.error(request, "Only SUBMITTED/REJECTED submissions can be approved.")
            return redirect('exams:submission_detail', pk=pk)

        with transaction.atomic():
            # Delete prior results for this submission (idempotent)
            Result.objects.filter(submission=sub).delete()

            created = 0
            for mark in sub.marks.select_related('student'):
                result = Result(
                    student=mark.student,
                    submission=sub,
                    academic_year=sub.academic_year,
                )
                result.calculate()
                result.save()
                created += 1

            sub.status = ExamMarkSubmission.Status.APPROVED
            sub.admin_remarks = ''
            sub.save(update_fields=['status', 'admin_remarks'])

        messages.success(request, f"Approved — {created} result(s) generated. You can publish now.")
        return redirect('exams:submission_detail', pk=pk)


# ============================================================
# ADMIN — reject submission (with remarks)
# ============================================================
class RejectSubmissionView(LoginRequiredMixin, AdminRequiredMixin, View):
    def post(self, request, pk):
        sub = get_object_or_404(ExamMarkSubmission, pk=pk)
        form = RejectForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Remarks are required to reject.")
            return redirect('exams:submission_detail', pk=pk)

        sub.status = ExamMarkSubmission.Status.REJECTED
        sub.admin_remarks = form.cleaned_data['remarks']
        sub.save(update_fields=['status', 'admin_remarks'])

        messages.warning(request, "Submission rejected — teacher notified via remarks.")
        return redirect('exams:submission_detail', pk=pk)


# ============================================================
# ADMIN — publish results for a submission
# ============================================================
class PublishResultsView(LoginRequiredMixin, AdminRequiredMixin, View):
    def post(self, request, pk):
        sub = get_object_or_404(ExamMarkSubmission, pk=pk)

        if sub.status != ExamMarkSubmission.Status.APPROVED:
            messages.error(request, "Approve the submission before publishing.")
            return redirect('exams:submission_detail', pk=pk)

        count = 0
        for r in Result.objects.filter(submission=sub, is_published=False):
            r.publish()
            from notifications.services import notify_student_and_parents
            notify_student_and_parents(
                r.student,
                "Exam result published",
                f"{sub.exam_name} results have been published.",
                category='EXAM',
                url='/exams/my-results/',
            )
            count += 1

        messages.success(request, f"Published {count} result(s) — students can now see them.")
        return redirect('exams:submission_detail', pk=pk)


# ============================================================
# ADMIN — all results
# ============================================================
class ResultListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    template_name = 'exams/result_list.html'
    context_object_name = 'results'
    paginate_by = 50

    def get_queryset(self):
        qs = Result.objects.select_related(
            'student', 'submission__class_subject__subject',
            'submission__class_subject__class_obj',
            'submission__academic_year'
        ).order_by('-created_at')

        year = self.request.GET.get('year')
        pub = self.request.GET.get('published')

        if year:
            qs = qs.filter(academic_year_id=year)
        if pub == '1':
            qs = qs.filter(is_published=True)
        elif pub == '0':
            qs = qs.filter(is_published=False)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['years'] = AcademicYear.objects.all()
        ctx['form'] = ResultFilterForm(self.request.GET or None)
        return ctx


class ResultDetailView(LoginRequiredMixin, AdminRequiredMixin, DetailView):
    model = Result
    template_name = 'exams/result_detail.html'
    context_object_name = 'result'


# ============================================================
# TEACHER — own submissions + status
# ============================================================
class TeacherSubmissionListView(LoginRequiredMixin, TeacherRequiredMixin, ListView):
    template_name = 'exams/teacher_submission_list.html'
    context_object_name = 'submissions'

    def get_queryset(self):
        return ExamMarkSubmission.objects.filter(
            teacher=self.request.user.teacher
        ).select_related(
            'class_subject__subject', 'class_subject__class_obj', 'academic_year'
        ).order_by('-created_at')


# ============================================================
# STUDENT — own published results
# ============================================================
class StudentResultsView(LoginRequiredMixin, StudentRequiredMixin, View):
    template_name = 'exams/student_results.html'

    def get(self, request):
        results = Result.objects.filter(
            student=request.user, is_published=True
        ).select_related(
            'submission__class_subject__subject',
            'submission__class_subject__class_obj',
            'academic_year',
        ).order_by('-submission__exam_name', 'submission__class_subject__subject__name')

        # Group by exam name for nicer display
        grouped = {}
        for r in results:
            grouped.setdefault(r.submission.exam_name, []).append(r)

        return render(request, self.template_name, {
            'grouped': grouped,
            'has_results': bool(results),
        })


# ============================================================
# STUDENT — report card
# ============================================================
class StudentReportCardView(LoginRequiredMixin, StudentRequiredMixin, View):
    template_name = 'exams/report_card.html'

    def get(self, request):
        year = AcademicYear.objects.filter(is_current=True).first()
        results = Result.objects.filter(
            student=request.user, is_published=True,
        ).select_related(
            'submission__class_subject__subject',
            'academic_year',
        )
        if year:
            results = results.filter(academic_year=year)

        results = results.order_by('submission__class_subject__subject__name')

        total_obtained = sum(float(r.obtained_marks) for r in results)
        total_max = sum(float(r.total_marks) for r in results)
        overall_pct = (total_obtained / total_max * 100) if total_max else 0

        return render(request, self.template_name, {
            'student': request.user.student_profile,
            'academic_year': year,
            'results': results,
            'total_obtained': total_obtained,
            'total_max': total_max,
            'overall_pct': round(overall_pct, 2),
        })
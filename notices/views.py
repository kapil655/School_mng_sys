from django.shortcuts import render, redirect
from django.views.generic import ListView, CreateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Q
from django.utils import timezone
from .models import Notice

class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL') or self.request.user.is_superuser
    def handle_no_permission(self):
        return redirect('accounts:dashboard')

class NoticeListView(LoginRequiredMixin, ListView):
    model = Notice
    template_name = 'notices/notice_list.html'
    context_object_name = 'notices'

    def get_queryset(self):
        qs = Notice.objects.filter(is_active=True).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
        )
        user = self.request.user
        if user.role == 'TEACHER':
            qs = qs.filter(audience__in=['ALL', 'TEACHERS'])
        elif user.role == 'STUDENT':
            qs = qs.filter(audience__in=['ALL', 'STUDENTS'])
            student = getattr(user, 'student_profile', None)
            if student and student.section_id:
                qs = qs.filter(
                    Q(target_grade__isnull=True)
                    | Q(target_grade_id=student.section.class_obj_id)
                )
            else:
                qs = qs.filter(target_grade__isnull=True)
        return qs.order_by('-is_pinned', '-date_posted')

class NoticeCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Notice
    fields = ['title', 'content', 'audience', 'is_active']
    template_name = 'notices/notice_form.html'
    success_url = reverse_lazy('notices:notice_list')

class NoticeDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Notice
    template_name = 'notices/confirm_delete.html'
    success_url = reverse_lazy('notices:notice_list')
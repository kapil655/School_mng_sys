from django.shortcuts import render, redirect
from django.views.generic import ListView, CreateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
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
        qs = Notice.objects.filter(is_active=True)
        user = self.request.user
        if user.role == 'TEACHER':
            return qs.filter(audience__in=['ALL', 'TEACHERS'])
        elif user.role == 'STUDENT':
            return qs.filter(audience__in=['ALL', 'STUDENTS'])
        return qs

class NoticeCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Notice
    fields = ['title', 'content', 'audience', 'is_active']
    template_name = 'notices/notice_form.html'
    success_url = reverse_lazy('notices:notice_list')

class NoticeDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Notice
    template_name = 'notices/confirm_delete.html'
    success_url = reverse_lazy('notices:notice_list')
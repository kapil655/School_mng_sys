from django.shortcuts import redirect, get_object_or_404
from django.views.generic import ListView, CreateView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from .models import FeeCategory, FeeStructure, Invoice, Payment
from .forms import FeeCategoryForm, FeeStructureForm, InvoiceForm, PaymentForm

class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'ACCOUNTANT') or self.request.user.is_superuser
    def handle_no_permission(self):
        messages.error(self.request, "Admin/Accountant access only.")
        return redirect('accounts:dashboard')

# ADMIN VIEWS
class FeeCategoryListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = FeeCategory
    template_name = 'fees/fee_category_list.html'
    context_object_name = 'categories'

class FeeCategoryCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = FeeCategory
    form_class = FeeCategoryForm
    template_name = 'fees/fee_category_form.html'
    success_url = reverse_lazy('fees:category_list')

class FeeStructureListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = FeeStructure
    template_name = 'fees/fee_structure_list.html'
    context_object_name = 'structures'

class FeeStructureCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = FeeStructure
    form_class = FeeStructureForm
    template_name = 'fees/fee_structure_form.html'
    success_url = reverse_lazy('fees:structure_list')

class InvoiceListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    model = Invoice
    template_name = 'fees/invoice_list.html'
    context_object_name = 'invoices'
    def get_queryset(self):
        return Invoice.objects.select_related('student', 'fee_structure__category').order_by('-created_at')

class InvoiceCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = 'fees/invoice_form.html'
    success_url = reverse_lazy('fees:invoice_list')

class RecordPaymentView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'fees/payment_form.html'
    
    def form_valid(self, form):
        invoice = get_object_or_404(Invoice, pk=self.kwargs['invoice_pk'])
        payment = form.save(commit=False)
        payment.invoice = invoice
        payment.save()
        
        # Update invoice
        invoice.amount_paid += payment.amount
        invoice.save()

        from notifications.services import notify_student_and_parents
        notify_student_and_parents(
            invoice.student,
            "Fee payment received",
            f"Payment of Rs. {payment.amount} recorded for {invoice.fee_structure.category.name}.",
            category='FEE',
            url='/fees/my-invoices/',
        )
        
        messages.success(self.request, f"Payment of {payment.amount} recorded.")
        return redirect('fees:invoice_list')

# STUDENT VIEW
class StudentInvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = 'fees/student_invoice_list.html'
    context_object_name = 'invoices'
    
    def get_queryset(self):
        return Invoice.objects.filter(student=self.request.user).select_related('fee_structure__category').order_by('-created_at')
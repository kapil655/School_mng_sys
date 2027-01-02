import io
import uuid
from decimal import Decimal

from django.shortcuts import redirect, get_object_or_404, render
from django.views.generic import (
    ListView, CreateView, UpdateView, DeleteView, TemplateView, View,
)
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from accounts.models import User
from .models import (
    Budget, Expense, FeeCategory, FeeDiscount, FeeStructure, Fine,
    Income, Invoice, Payment, StaffSalary, StudentFeeRecord, Supplier,
)
from .forms import (
    BudgetForm, ExpenseForm, FeeCategoryForm, FeeDiscountForm,
    FeeStructureForm, FineForm, IncomeForm, InvoiceForm,
    PaymentForm, StaffSalaryForm, StudentFeeRecordForm, SupplierForm,
)


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in ('ADMIN', 'SUPER_ADMIN', 'ACCOUNTANT') or self.request.user.is_superuser
    def handle_no_permission(self):
        messages.error(self.request, "Admin/Accountant access only.")
        return redirect('accounts:dashboard')


class AccountantRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return (
            getattr(self.request.user, 'role', '') == 'ACCOUNTANT'
            or self.request.user.is_superuser
            or getattr(self.request.user, 'role', '') in (
                'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL'
            )
        )

    def handle_no_permission(self):
        messages.error(self.request, "Accountant access only.")
        if not self.request.user.is_authenticated:
            return redirect('accounts:login')
        return redirect('accounts:dashboard')


# ==========================================
# ACCOUNTANT DASHBOARD
# ==========================================
class AccountantDashboardView(LoginRequiredMixin, AccountantRequiredMixin, TemplateView):
    template_name = 'fees/accountant_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        fee_collections = Payment.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        other_income = Income.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        expenses = Expense.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        paid_salaries = StaffSalary.objects.filter(
            status=StaffSalary.Status.PAID
        )
        salary_expenses = sum(
            (salary.net_salary for salary in paid_salaries),
            Decimal('0'),
        )
        pending_fees = sum(
            (invoice.remaining for invoice in Invoice.objects.exclude(
                status=Invoice.Status.PAID
            )),
            Decimal('0'),
        )
        pending_fines = Fine.objects.filter(
            status=Fine.Status.PENDING
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')

        context.update({
            'fee_collections': fee_collections,
            'income_total': fee_collections + other_income,
            'expense_total': expenses + salary_expenses,
            'pending_fees': pending_fees,
            'pending_fines': pending_fines,
            'student_count': User.objects.filter(
                role='STUDENT', is_active=True
            ).count(),
            'unpaid_invoices': Invoice.objects.exclude(
                status=Invoice.Status.PAID
            ).count(),
            'recent_payments': Payment.objects.select_related(
                'invoice__student', 'invoice__fee_structure__category'
            ).order_by('-payment_date')[:8],
            'recent_expenses': Expense.objects.order_by('-expense_date')[:8],
            'today': timezone.localdate(),
        })
        return context


class AccountantFinanceListView(LoginRequiredMixin, AccountantRequiredMixin, ListView):
    template_name = 'fees/accountant_finance_list.html'
    paginate_by = 25
    module_title = ''
    add_url = ''
    edit_url = ''
    delete_url = ''
    search_fields = ()

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '').strip()
        if query and self.search_fields:
            search = Q()
            for field in self.search_fields:
                search |= Q(**{f"{field}__icontains": query})
            queryset = queryset.filter(search)
        if status and hasattr(self.model, 'status'):
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'module_title': self.module_title,
            'add_url': self.add_url,
            'edit_url': self.edit_url,
            'delete_url': self.delete_url,
            'search_query': self.request.GET.get('q', ''),
            'selected_status': self.request.GET.get('status', ''),
            'status_choices': getattr(self.model, 'Status', None),
        })
        return context


class AccountantCreateView(LoginRequiredMixin, AccountantRequiredMixin, CreateView):
    template_name = 'fees/accountant_form.html'
    module_title = ''
    cancel_url = ''

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'module_title': self.module_title,
            'cancel_url': self.cancel_url,
        })
        return context

    def form_valid(self, form):
        messages.success(self.request, f"{self.module_title} saved.")
        return super().form_valid(form)


class AccountantUpdateView(LoginRequiredMixin, AccountantRequiredMixin, UpdateView):
    template_name = 'fees/accountant_form.html'
    module_title = ''
    cancel_url = ''

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'module_title': self.module_title,
            'cancel_url': self.cancel_url,
        })
        return context

    def form_valid(self, form):
        messages.success(self.request, f"{self.module_title} updated.")
        return super().form_valid(form)


class AccountantDeleteView(LoginRequiredMixin, AccountantRequiredMixin, DeleteView):
    template_name = 'fees/accountant_confirm_delete.html'
    module_title = ''
    cancel_url = ''

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'module_title': self.module_title,
            'cancel_url': self.cancel_url,
        })
        return context

    def form_valid(self, form):
        messages.success(self.request, f"{self.module_title} deleted.")
        return super().form_valid(form)


# ==========================================
# STUDENT FEES AND COLLECTION
# ==========================================
class AccountantInvoiceListView(LoginRequiredMixin, AccountantRequiredMixin, ListView):
    template_name = 'fees/accountant_invoice_list.html'
    context_object_name = 'invoices'
    paginate_by = 25
    mode = 'all'

    def get_queryset(self):
        queryset = Invoice.objects.select_related(
            'student', 'fee_structure__category',
            'fee_structure__academic_year', 'fee_structure__class_obj',
        ).order_by('-created_at')
        status = self.request.GET.get('status', '')
        query = self.request.GET.get('q', '').strip()
        if self.mode == 'pending':
            queryset = queryset.exclude(status=Invoice.Status.PAID)
        elif self.mode == 'admission':
            queryset = queryset.filter(
                fee_structure__category__name__icontains='admission'
            )
        if status in ('UNPAID', 'PARTIAL', 'PAID'):
            queryset = queryset.filter(status=status)
        if query:
            queryset = queryset.filter(
                Q(student__first_name__icontains=query)
                | Q(student__last_name__icontains=query)
                | Q(student__email__icontains=query)
                | Q(fee_structure__category__name__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'mode': self.mode,
            'selected_status': self.request.GET.get('status', ''),
            'search_query': self.request.GET.get('q', ''),
            'page_title': {
                'all': 'Student Fee Management',
                'pending': 'Pending Fees',
                'admission': 'Admission Fees',
            }.get(self.mode, 'Student Fees'),
        })
        return context


class StudentFeeManagementView(AccountantInvoiceListView):
    mode = 'all'


class FeeCollectionView(AccountantInvoiceListView):
    mode = 'pending'


class PendingFeesView(AccountantInvoiceListView):
    mode = 'pending'


class AdmissionFeesView(AccountantInvoiceListView):
    mode = 'admission'


class PaymentHistoryView(LoginRequiredMixin, AccountantRequiredMixin, ListView):
    model = Payment
    template_name = 'fees/accountant_payment_history.html'
    context_object_name = 'payments'
    paginate_by = 25

    def get_queryset(self):
        queryset = Payment.objects.select_related(
            'invoice__student', 'invoice__fee_structure__category',
            'collected_by',
        ).order_by('-payment_date')
        query = self.request.GET.get('q', '').strip()
        date_from = self.request.GET.get('from', '')
        date_to = self.request.GET.get('to', '')
        if query:
            queryset = queryset.filter(
                Q(reference__icontains=query)
                | Q(receipt_number__icontains=query)
                | Q(invoice__student__first_name__icontains=query)
                | Q(invoice__student__last_name__icontains=query)
            )
        if date_from:
            queryset = queryset.filter(payment_date__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(payment_date__date__lte=date_to)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'search_query': self.request.GET.get('q', ''),
            'date_from': self.request.GET.get('from', ''),
            'date_to': self.request.GET.get('to', ''),
        })
        return context


class PaymentReceiptView(LoginRequiredMixin, AccountantRequiredMixin, TemplateView):
    template_name = 'fees/accountant_receipt.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['payment'] = get_object_or_404(
            Payment.objects.select_related(
                'invoice__student',
                'invoice__fee_structure__category',
                'collected_by',
            ),
            pk=self.kwargs['pk'],
        )
        return context


# ==========================================
# ACCOUNTANT CRUD MODULES
# ==========================================
class StaffSalaryListView(AccountantFinanceListView):
    model = StaffSalary
    module_title = 'Staff Salary Management'
    add_url = 'fees:salary_add'
    edit_url = 'fees:salary_edit'
    delete_url = 'fees:salary_delete'
    search_fields = ('staff__first_name', 'staff__last_name', 'reference')


class StaffSalaryCreateView(AccountantCreateView):
    model = StaffSalary
    form_class = StaffSalaryForm
    module_title = 'Staff Salary'
    cancel_url = 'fees:salary_list'
    success_url = reverse_lazy('fees:salary_list')


class StaffSalaryUpdateView(AccountantUpdateView):
    model = StaffSalary
    form_class = StaffSalaryForm
    module_title = 'Staff Salary'
    cancel_url = 'fees:salary_list'
    success_url = reverse_lazy('fees:salary_list')


class StaffSalaryDeleteView(AccountantDeleteView):
    model = StaffSalary
    module_title = 'Staff Salary'
    cancel_url = 'fees:salary_list'
    success_url = reverse_lazy('fees:salary_list')


class ExpenseListView(AccountantFinanceListView):
    model = Expense
    module_title = 'Expense Management'
    add_url = 'fees:expense_add'
    edit_url = 'fees:expense_edit'
    delete_url = 'fees:expense_delete'
    search_fields = ('category', 'description', 'paid_to', 'reference')


class ExpenseCreateView(AccountantCreateView):
    model = Expense
    form_class = ExpenseForm
    module_title = 'Expense'
    cancel_url = 'fees:expense_list'
    success_url = reverse_lazy('fees:expense_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ExpenseUpdateView(AccountantUpdateView):
    model = Expense
    form_class = ExpenseForm
    module_title = 'Expense'
    cancel_url = 'fees:expense_list'
    success_url = reverse_lazy('fees:expense_list')


class ExpenseDeleteView(AccountantDeleteView):
    model = Expense
    module_title = 'Expense'
    cancel_url = 'fees:expense_list'
    success_url = reverse_lazy('fees:expense_list')


class IncomeListView(AccountantFinanceListView):
    model = Income
    module_title = 'Income Management'
    add_url = 'fees:income_add'
    edit_url = 'fees:income_edit'
    delete_url = 'fees:income_delete'
    search_fields = ('source', 'description', 'reference')


class IncomeCreateView(AccountantCreateView):
    model = Income
    form_class = IncomeForm
    module_title = 'Income'
    cancel_url = 'fees:income_list'
    success_url = reverse_lazy('fees:income_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class IncomeUpdateView(AccountantUpdateView):
    model = Income
    form_class = IncomeForm
    module_title = 'Income'
    cancel_url = 'fees:income_list'
    success_url = reverse_lazy('fees:income_list')


class IncomeDeleteView(AccountantDeleteView):
    model = Income
    module_title = 'Income'
    cancel_url = 'fees:income_list'
    success_url = reverse_lazy('fees:income_list')


class FineListView(AccountantFinanceListView):
    model = Fine
    module_title = 'Fine Management'
    add_url = 'fees:fine_add'
    edit_url = 'fees:fine_edit'
    delete_url = 'fees:fine_delete'
    search_fields = ('student__first_name', 'student__last_name', 'reason', 'reference')


class FineCreateView(AccountantCreateView):
    model = Fine
    form_class = FineForm
    module_title = 'Fine'
    cancel_url = 'fees:fine_list'
    success_url = reverse_lazy('fees:fine_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class FineUpdateView(AccountantUpdateView):
    model = Fine
    form_class = FineForm
    module_title = 'Fine'
    cancel_url = 'fees:fine_list'
    success_url = reverse_lazy('fees:fine_list')


class FineDeleteView(AccountantDeleteView):
    model = Fine
    module_title = 'Fine'
    cancel_url = 'fees:fine_list'
    success_url = reverse_lazy('fees:fine_list')


class DiscountListView(AccountantFinanceListView):
    model = FeeDiscount
    module_title = 'Scholarships & Discounts'
    add_url = 'fees:discount_add'
    edit_url = ''
    delete_url = 'fees:discount_delete'
    search_fields = ('reason', 'invoice__student__first_name', 'invoice__student__last_name')


class DiscountCreateView(AccountantCreateView):
    model = FeeDiscount
    form_class = FeeDiscountForm
    module_title = 'Scholarship / Discount'
    cancel_url = 'fees:discount_list'
    success_url = reverse_lazy('fees:discount_list')

    def form_valid(self, form):
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().get(
                pk=form.cleaned_data['invoice'].pk
            )
            discount = form.save(commit=False)
            discount.invoice = invoice
            discount.approved_by = self.request.user
            discount.save()
            invoice.amount_due -= discount.amount
            invoice.save()
        messages.success(self.request, "Scholarship / discount applied.")
        return redirect(self.success_url)


class DiscountDeleteView(AccountantDeleteView):
    model = FeeDiscount
    module_title = 'Scholarship / Discount'
    cancel_url = 'fees:discount_list'
    success_url = reverse_lazy('fees:discount_list')

    def form_valid(self, form):
        with transaction.atomic():
            discount = FeeDiscount.objects.select_for_update().select_related(
                'invoice'
            ).get(pk=self.object.pk)
            invoice = Invoice.objects.select_for_update().get(pk=discount.invoice_id)
            invoice.amount_due += discount.amount
            invoice.save()
            discount.delete()
        messages.success(self.request, "Scholarship / discount removed.")
        return redirect(self.success_url)


class SupplierListView(AccountantFinanceListView):
    model = Supplier
    module_title = 'Supplier Management'
    add_url = 'fees:supplier_add'
    edit_url = 'fees:supplier_edit'
    delete_url = 'fees:supplier_delete'
    search_fields = ('name', 'contact_person', 'phone', 'email')


class SupplierCreateView(AccountantCreateView):
    model = Supplier
    form_class = SupplierForm
    module_title = 'Supplier'
    cancel_url = 'fees:supplier_list'
    success_url = reverse_lazy('fees:supplier_list')


class SupplierUpdateView(AccountantUpdateView):
    model = Supplier
    form_class = SupplierForm
    module_title = 'Supplier'
    cancel_url = 'fees:supplier_list'
    success_url = reverse_lazy('fees:supplier_list')


class SupplierDeleteView(AccountantDeleteView):
    model = Supplier
    module_title = 'Supplier'
    cancel_url = 'fees:supplier_list'
    success_url = reverse_lazy('fees:supplier_list')


class BudgetListView(AccountantFinanceListView):
    model = Budget
    module_title = 'Budget Management'
    add_url = 'fees:budget_add'
    edit_url = 'fees:budget_edit'
    delete_url = 'fees:budget_delete'
    search_fields = ('name', 'fiscal_year', 'category')


class BudgetCreateView(AccountantCreateView):
    model = Budget
    form_class = BudgetForm
    module_title = 'Budget'
    cancel_url = 'fees:budget_list'
    success_url = reverse_lazy('fees:budget_list')


class BudgetUpdateView(AccountantUpdateView):
    model = Budget
    form_class = BudgetForm
    module_title = 'Budget'
    cancel_url = 'fees:budget_list'
    success_url = reverse_lazy('fees:budget_list')


class BudgetDeleteView(AccountantDeleteView):
    model = Budget
    module_title = 'Budget'
    cancel_url = 'fees:budget_list'
    success_url = reverse_lazy('fees:budget_list')


# ==========================================
# FINANCIAL REPORTS
# ==========================================
class FinancialReportView(LoginRequiredMixin, AccountantRequiredMixin, TemplateView):
    template_name = 'fees/accountant_report.html'

    report_choices = [
        ('summary', 'Financial Summary'),
        ('fees', 'Fee Collection'),
        ('expenses', 'Expenses'),
        ('income', 'Other Income'),
        ('salary', 'Staff Salary'),
        ('fines', 'School Fines'),
        ('budgets', 'Budgets'),
    ]

    def get_report_data(self, report_type):
        if report_type == 'fees':
            rows = Payment.objects.select_related(
                'invoice__student', 'invoice__fee_structure__category'
            ).order_by('-payment_date')
            return (
                ['Receipt', 'Student', 'Category', 'Amount', 'Date', 'Method'],
                [
                    [
                        payment.receipt_number or '',
                        payment.invoice.student.get_full_name(),
                        payment.invoice.fee_structure.category.name,
                        payment.amount,
                        payment.payment_date.date(),
                        payment.get_method_display(),
                    ]
                    for payment in rows
                ],
            )
        if report_type == 'expenses':
            rows = Expense.objects.order_by('-expense_date')
            return (
                ['Date', 'Category', 'Description', 'Paid To', 'Amount', 'Reference'],
                [
                    [
                        item.expense_date,
                        item.category,
                        item.description,
                        item.paid_to,
                        item.amount,
                        item.reference,
                    ]
                    for item in rows
                ],
            )
        if report_type == 'income':
            rows = Income.objects.order_by('-income_date')
            return (
                ['Date', 'Source', 'Description', 'Amount', 'Reference'],
                [
                    [
                        item.income_date,
                        item.source,
                        item.description,
                        item.amount,
                        item.reference,
                    ]
                    for item in rows
                ],
            )
        if report_type == 'salary':
            rows = StaffSalary.objects.select_related('staff').order_by('-month')
            return (
                ['Staff', 'Month', 'Basic', 'Allowances', 'Deductions', 'Net', 'Status'],
                [
                    [
                        item.staff.get_full_name(),
                        item.month,
                        item.basic_salary,
                        item.allowances,
                        item.deductions,
                        item.net_salary,
                        item.get_status_display(),
                    ]
                    for item in rows
                ],
            )
        if report_type == 'fines':
            rows = Fine.objects.select_related('student').order_by('-fine_date')
            return (
                ['Student', 'Reason', 'Amount', 'Status', 'Fine Date', 'Paid Date'],
                [
                    [
                        item.student.get_full_name(),
                        item.reason,
                        item.amount,
                        item.get_status_display(),
                        item.fine_date,
                        item.paid_date,
                    ]
                    for item in rows
                ],
            )
        if report_type == 'budgets':
            rows = Budget.objects.order_by('-created_at')
            return (
                ['Name', 'Fiscal Year', 'Category', 'Allocated', 'Spent', 'Remaining'],
                [
                    [
                        item.name,
                        item.fiscal_year,
                        item.category,
                        item.allocated_amount,
                        item.spent_amount,
                        item.remaining_amount,
                    ]
                    for item in rows
                ],
            )

        fee_income = Payment.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        other_income = Income.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        expenses = Expense.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        paid_salaries = sum(
            (salary.net_salary for salary in StaffSalary.objects.filter(
                status=StaffSalary.Status.PAID
            )),
            Decimal('0'),
        )
        pending_fees = sum(
            (invoice.remaining for invoice in Invoice.objects.exclude(
                status=Invoice.Status.PAID
            )),
            Decimal('0'),
        )
        return (
            ['Metric', 'Amount'],
            [
                ['Fee collections', fee_income],
                ['Other income', other_income],
                ['Total income', fee_income + other_income],
                ['Expenses', expenses],
                ['Paid salaries', paid_salaries],
                ['Total expenses', expenses + paid_salaries],
                ['Pending fees', pending_fees],
            ],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        report_type = self.request.GET.get('report', 'summary')
        headers, rows = self.get_report_data(report_type)
        context.update({
            'report_type': report_type,
            'report_choices': self.report_choices,
            'headers': headers,
            'rows': rows[:250],
        })
        return context

    def get(self, request, *args, **kwargs):
        export_format = request.GET.get('export', '')
        if export_format not in ('xlsx', 'pdf'):
            return super().get(request, *args, **kwargs)

        report_type = request.GET.get('report', 'summary')
        headers, rows = self.get_report_data(report_type)
        title = dict(self.report_choices).get(report_type, 'Financial Report')

        if export_format == 'xlsx':
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = 'Financial Report'
            sheet.append(headers)
            for row in rows:
                sheet.append(row)
            for cell in sheet[1]:
                cell.font = cell.font.copy(bold=True)
            output = io.BytesIO()
            workbook.save(output)
            response = HttpResponse(
                output.getvalue(),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            )
            response['Content-Disposition'] = (
                f'attachment; filename="finance-{report_type}.xlsx"'
            )
            return response

        output = io.BytesIO()
        document = SimpleDocTemplate(output, pagesize=A4)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(title, styles['Title']),
            Spacer(1, 12),
            Table([headers] + rows, repeatRows=1),
        ]
        elements[-1].setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#343a40')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        document.build(elements)
        response = HttpResponse(output.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = (
            f'attachment; filename="finance-{report_type}.pdf"'
        )
        return response


class AccountantProfileView(LoginRequiredMixin, AccountantRequiredMixin, View):
    def get(self, request):
        return redirect('accounts:profile')


@login_required
@require_http_methods(['GET', 'POST'])
def fee_management(request):
    if not (
        request.user.is_superuser
        or request.user.role in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL', 'ACCOUNTANT')
    ):
        raise PermissionDenied

    action = request.POST.get('action') if request.method == 'POST' else ''
    category_id = (
        request.POST.get('category_id')
        if action == 'save_category'
        else request.GET.get('edit_category')
    )
    record_id = (
        request.POST.get('record_id')
        if action == 'save_record'
        else request.GET.get('edit_record')
    )
    category_instance = (
        get_object_or_404(FeeCategory, pk=category_id)
        if category_id and category_id.isdigit()
        else None
    )
    record_instance = (
        get_object_or_404(StudentFeeRecord, pk=record_id)
        if record_id and record_id.isdigit()
        else None
    )
    category_form = FeeCategoryForm(
        request.POST if action == 'save_category' else None,
        instance=category_instance,
    )
    record_form = StudentFeeRecordForm(
        request.POST if action == 'save_record' else None,
        instance=record_instance,
    )
    if action == 'save_category' and category_form.is_valid():
        category_form.save()
        messages.success(request, 'Fee category saved.')
        return redirect('fees:management')
    if action == 'save_record' and record_form.is_valid():
        record_form.save()
        messages.success(request, 'Student fee record saved.')
        return redirect('fees:management')

    return render(request, 'fees/fee_management.html', {
        'category_form': category_form,
        'record_form': record_form,
        'categories': FeeCategory.objects.select_related('grade').all(),
        'records': StudentFeeRecord.objects.select_related(
            'student', 'fee_category', 'fee_category__grade'
        ).order_by('due_date', 'student__first_name'),
    })


@login_required
@require_http_methods(['POST'])
def delete_student_fee_record(request, pk):
    if not (
        request.user.is_superuser
        or request.user.role in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL', 'ACCOUNTANT')
    ):
        raise PermissionDenied
    get_object_or_404(StudentFeeRecord, pk=pk).delete()
    messages.success(request, 'Student fee record deleted.')
    return redirect('fees:management')


@login_required
@require_http_methods(['POST'])
def delete_fee_category(request, pk):
    if not (
        request.user.is_superuser
        or request.user.role in ('ADMIN', 'SUPER_ADMIN', 'PRINCIPAL', 'ACCOUNTANT')
    ):
        raise PermissionDenied
    category = get_object_or_404(FeeCategory, pk=pk)
    if FeeStructure.objects.filter(category=category).exists():
        messages.error(request, 'This category is used by fee structures and cannot be removed.')
    else:
        category.delete()
        messages.success(request, 'Fee category deleted.')
    return redirect('fees:management')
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
        return Invoice.objects.select_related(
            'student', 'fee_structure__category'
        ).order_by('-created_at')


class InvoiceCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = 'fees/invoice_form.html'
    success_url = reverse_lazy('fees:invoice_list')


class RecordPaymentView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'fees/payment_form.html'

    def dispatch(self, request, *args, **kwargs):
        self.invoice = get_object_or_404(
            Invoice.objects.select_related(
                'student', 'fee_structure__category'
            ),
            pk=kwargs['invoice_pk'],
        )
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['invoice'] = self.invoice
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['invoice'] = self.invoice
        return context

    def form_valid(self, form):
        if self.invoice.status == Invoice.Status.PAID:
            messages.error(self.request, "This invoice is already paid.")
            return redirect('fees:invoice_list')

        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().get(pk=self.invoice.pk)
            amount = form.cleaned_data['amount']
            if amount > invoice.remaining:
                form.add_error(
                    'amount',
                    f"Payment cannot exceed the remaining balance of Rs. {invoice.remaining}.",
                )
                return self.form_invalid(form)

            payment = form.save(commit=False)
            payment.invoice = invoice
            payment.collected_by = self.request.user
            payment.receipt_number = f"PAY-{uuid.uuid4().hex[:12]}"
            payment.save()

            invoice.amount_paid += amount
            invoice.save()

        messages.success(self.request, f"Payment of {payment.amount} recorded.")
        return redirect('fees:payment_receipt', pk=payment.pk)


# STUDENT VIEW
class StudentInvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = 'fees/student_invoice_list.html'
    context_object_name = 'invoices'

    def get_queryset(self):
        return Invoice.objects.filter(
            student=self.request.user
        ).select_related('fee_structure__category').order_by('-created_at')
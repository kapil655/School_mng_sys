from django import forms
from django.utils import timezone

from accounts.models import User
from .models import (
    Budget, Expense, FeeCategory, FeeDiscount, FeeStructure, Fine,
    Income, Invoice, Payment, StaffSalary, StudentFeeRecord, Supplier,
)


class FeeCategoryForm(forms.ModelForm):
    class Meta:
        model = FeeCategory
        fields = ['name', 'fee_type', 'amount', 'grade', 'is_optional']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Tuition Fee, Transport Fee, Exam Fee'
            }),
            'fee_type': forms.Select(attrs={'class': 'form-select'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'grade': forms.Select(attrs={'class': 'form-select'}),
            'is_optional': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount < 0:
            raise forms.ValidationError('Amount cannot be negative.')
        return amount


class StudentFeeRecordForm(forms.ModelForm):
    class Meta:
        model = StudentFeeRecord
        fields = [
            'student', 'fee_category', 'amount_due', 'amount_paid',
            'discount', 'late_fine', 'due_date', 'paid_date',
        ]
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'fee_category': forms.Select(attrs={'class': 'form-select'}),
            'amount_due': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'amount_paid': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'discount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'late_fine': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'paid_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = User.objects.filter(
            role=User.Role.STUDENT,
            is_active=True,
        ).order_by('first_name', 'last_name')


class FeeStructureForm(forms.ModelForm):
    class Meta:
        model = FeeStructure
        fields = ['academic_year', 'class_obj', 'category', 'amount', 'due_date']
        widgets = {
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'class_obj': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 5000.00',
                'step': '0.01'
            }),
            'due_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
        }


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ['student', 'fee_structure', 'amount_due']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'fee_structure': forms.Select(attrs={'class': 'form-select'}),
            'amount_due': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active students in the dropdown
        self.fields['student'].queryset = self.fields['student'].queryset.filter(
            role='STUDENT', is_active=True
        ).order_by('first_name')


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['amount', 'reference', 'method']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Amount paid',
                'step': '0.01'
            }),
            'reference': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Receipt No / Transaction ID (optional)'
            }),
            'method': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        self.invoice = kwargs.pop('invoice', None)
        super().__init__(*args, **kwargs)

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError("Payment amount must be greater than zero.")
        if self.invoice and amount > self.invoice.remaining:
            raise forms.ValidationError(
                f"Payment cannot exceed the remaining balance of Rs. {self.invoice.remaining}."
            )
        return amount

    def clean_reference(self):
        reference = self.cleaned_data.get('reference', '').strip()
        if reference and Payment.objects.filter(
            reference__iexact=reference
        ).exists():
            raise forms.ValidationError(
                "A payment with this transaction reference already exists."
            )
        return reference


class StaffSalaryForm(forms.ModelForm):
    class Meta:
        model = StaffSalary
        fields = [
            'staff', 'month', 'basic_salary', 'allowances', 'deductions',
            'status', 'payment_date', 'reference', 'notes',
        ]
        widgets = {
            'staff': forms.Select(attrs={'class': 'form-select'}),
            'month': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'basic_salary': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'allowances': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'deductions': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'payment_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['staff'].queryset = User.objects.filter(
            role__in=['TEACHER', 'ACCOUNTANT', 'LIBRARIAN'],
            is_active=True,
        ).order_by('first_name')

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')
        payment_date = cleaned.get('payment_date')
        if status == StaffSalary.Status.PAID and not payment_date:
            self.add_error('payment_date', "Payment date is required when salary is paid.")
        return cleaned


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['category', 'description', 'amount', 'expense_date', 'reference', 'paid_to']
        widgets = {
            'category': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'expense_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
            'paid_to': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError("Expense amount must be greater than zero.")
        return amount


class IncomeForm(forms.ModelForm):
    class Meta:
        model = Income
        fields = ['source', 'description', 'amount', 'income_date', 'reference']
        widgets = {
            'source': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'income_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError("Income amount must be greater than zero.")
        return amount


class FineForm(forms.ModelForm):
    class Meta:
        model = Fine
        fields = ['student', 'reason', 'amount', 'status', 'fine_date', 'paid_date', 'reference', 'notes']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'reason': forms.TextInput(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'fine_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'paid_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = User.objects.filter(
            role='STUDENT', is_active=True
        ).order_by('first_name')

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError("Fine amount must be greater than zero.")
        return amount

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')
        paid_date = cleaned.get('paid_date')
        if status == Fine.Status.PAID and not paid_date:
            self.add_error('paid_date', "Paid date is required for a paid fine.")
        return cleaned


class FeeDiscountForm(forms.ModelForm):
    class Meta:
        model = FeeDiscount
        fields = ['invoice', 'discount_type', 'amount', 'reason']
        widgets = {
            'invoice': forms.Select(attrs={'class': 'form-select'}),
            'discount_type': forms.Select(attrs={'class': 'form-select'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'reason': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['invoice'].queryset = Invoice.objects.filter(
            status__in=[Invoice.Status.UNPAID, Invoice.Status.PARTIAL]
        ).select_related('student', 'fee_structure__category')

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError("Discount amount must be greater than zero.")
        return amount

    def clean(self):
        cleaned = super().clean()
        invoice = cleaned.get('invoice')
        amount = cleaned.get('amount')
        if invoice and amount and amount > invoice.remaining:
            self.add_error(
                'amount',
                f"Discount cannot exceed the remaining balance of Rs. {invoice.remaining}.",
            )
        return cleaned


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ['name', 'contact_person', 'phone', 'email', 'address', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ['name', 'fiscal_year', 'category', 'allocated_amount', 'spent_amount', 'notes']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'fiscal_year': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.TextInput(attrs={'class': 'form-control'}),
            'allocated_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'spent_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def clean(self):
        cleaned = super().clean()
        allocated = cleaned.get('allocated_amount')
        spent = cleaned.get('spent_amount') or 0
        if allocated is not None and spent > allocated:
            self.add_error('spent_amount', "Spent amount cannot exceed the allocated amount.")
        return cleaned
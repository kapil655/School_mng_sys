from datetime import date

from django.test import TestCase
from django.urls import reverse

from academics.models import AcademicYear, Class
from accounts.models import User
from .models import (
    Expense, FeeCategory, FeeDiscount, FeeStructure, Invoice, Payment,
)


class AccountantDashboardTests(TestCase):
    def setUp(self):
        self.accountant = User.objects.create_user(
            email='accountant@example.com',
            password='test-password',
            first_name='Finance',
            role='ACCOUNTANT',
        )
        self.student = User.objects.create_user(
            email='fee-student@example.com',
            password='test-password',
            first_name='Fee',
            last_name='Student',
            role='STUDENT',
        )
        self.year = AcademicYear.objects.create(
            name='2026-2027',
            start_date=date(2026, 7, 1),
            end_date=date(2027, 6, 30),
            is_current=True,
        )
        self.class_obj = Class.objects.create(name='Class 1', order=1)
        self.category = FeeCategory.objects.create(name='Tuition Fee')
        self.structure = FeeStructure.objects.create(
            academic_year=self.year,
            class_obj=self.class_obj,
            category=self.category,
            amount=5000,
            due_date=date(2026, 8, 1),
        )
        self.invoice = Invoice.objects.create(
            student=self.student,
            fee_structure=self.structure,
            amount_due=5000,
        )

    def test_accountant_dashboard_uses_database_totals(self):
        Payment.objects.create(
            invoice=self.invoice,
            amount=1000,
            reference='FEE-1000',
            method=Payment.Method.CASH,
            collected_by=self.accountant,
        )
        self.invoice.amount_paid = 1000
        self.invoice.save()
        Expense.objects.create(
            category='Utilities',
            description='Electricity',
            amount=500,
            created_by=self.accountant,
        )

        self.client.force_login(self.accountant)
        response = self.client.get(
            reverse('fees:accountant_dashboard'),
            secure=True,
            HTTP_HOST='localhost',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['fee_collections'], 1000)
        self.assertEqual(response.context['expense_total'], 500)
        self.assertEqual(response.context['pending_fees'], 4000)

    def test_student_cannot_open_accountant_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(
            reverse('fees:accountant_dashboard'),
            secure=True,
            HTTP_HOST='localhost',
        )
        self.assertRedirects(
            response,
            reverse('accounts:dashboard'),
            fetch_redirect_response=False,
        )

    def test_anonymous_user_is_sent_to_login(self):
        response = self.client.get(
            reverse('fees:accountant_dashboard'),
            secure=True,
            HTTP_HOST='localhost',
        )
        self.assertRedirects(
            response,
            reverse('accounts:login'),
            fetch_redirect_response=False,
        )

    def test_fee_payment_updates_invoice_and_generates_receipt(self):
        self.client.force_login(self.accountant)
        response = self.client.post(
            reverse('fees:record_payment', args=[self.invoice.pk]),
            {
                'amount': '1500.00',
                'reference': 'BANK-1500',
                'method': Payment.Method.BANK,
            },
            secure=True,
            HTTP_HOST='localhost',
        )

        self.invoice.refresh_from_db()
        payment = Payment.objects.get(reference='BANK-1500')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.invoice.amount_paid, 1500)
        self.assertEqual(self.invoice.status, Invoice.Status.PARTIAL)
        self.assertTrue(payment.receipt_number.startswith('PAY-'))
        self.assertEqual(payment.collected_by, self.accountant)

    def test_duplicate_payment_reference_is_rejected(self):
        Payment.objects.create(
            invoice=self.invoice,
            amount=100,
            reference='DUPLICATE-REF',
        )
        self.client.force_login(self.accountant)

        response = self.client.post(
            reverse('fees:record_payment', args=[self.invoice.pk]),
            {
                'amount': '100.00',
                'reference': 'duplicate-ref',
                'method': Payment.Method.CASH,
            },
            secure=True,
            HTTP_HOST='localhost',
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        self.assertEqual(Payment.objects.filter(reference='DUPLICATE-REF').count(), 1)

    def test_discount_updates_invoice_balance_once(self):
        self.client.force_login(self.accountant)
        response = self.client.post(
            reverse('fees:discount_add'),
            {
                'invoice': self.invoice.pk,
                'discount_type': FeeDiscount.DiscountType.SCHOLARSHIP,
                'amount': '500.00',
                'reason': 'Merit scholarship',
            },
            secure=True,
            HTTP_HOST='localhost',
        )

        self.invoice.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.invoice.amount_due, 4500)
        self.assertEqual(FeeDiscount.objects.count(), 1)

    def test_expense_crud_is_available_to_accountant(self):
        self.client.force_login(self.accountant)
        response = self.client.post(
            reverse('fees:expense_add'),
            {
                'category': 'Office',
                'description': 'Printer paper',
                'amount': '250.00',
                'expense_date': '2026-12-24',
                'reference': 'EXP-001',
                'paid_to': 'Supplier',
            },
            secure=True,
            HTTP_HOST='localhost',
        )

        expense = Expense.objects.get(reference='EXP-001')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(expense.created_by, self.accountant)

    def test_financial_report_excel_and_pdf_exports(self):
        self.client.force_login(self.accountant)
        xlsx = self.client.get(
            reverse('fees:reports'),
            {'report': 'fees', 'export': 'xlsx'},
            secure=True,
            HTTP_HOST='localhost',
        )
        pdf = self.client.get(
            reverse('fees:reports'),
            {'report': 'fees', 'export': 'pdf'},
            secure=True,
            HTTP_HOST='localhost',
        )

        self.assertEqual(xlsx.status_code, 200)
        self.assertEqual(
            xlsx['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf['Content-Type'], 'application/pdf')

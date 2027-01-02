from decimal import Decimal
import uuid

from django.db import models
from django.utils import timezone
from academics.models import AcademicYear, Class, Grade
from accounts.models import User


class FeeCategory(models.Model):
    class FeeType(models.TextChoices):
        ONE_TIME = 'ONE_TIME', 'One-time'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        ANNUAL = 'ANNUAL', 'Annual'
        OPTIONAL = 'OPTIONAL', 'Optional'

    name = models.CharField(max_length=100)
    fee_type = models.CharField(
        max_length=12,
        choices=FeeType.choices,
        default=FeeType.ONE_TIME,
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    grade = models.ForeignKey(
        Grade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fee_categories',
    )
    is_optional = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class FeeStructure(models.Model):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE)
    class_obj     = models.ForeignKey(Class, on_delete=models.CASCADE)
    category      = models.ForeignKey(FeeCategory, on_delete=models.CASCADE)
    amount        = models.DecimalField(max_digits=10, decimal_places=2)
    due_date      = models.DateField()

    class Meta:
        unique_together = ('academic_year', 'class_obj', 'category')
        verbose_name = 'Fee Structure'
        verbose_name_plural = 'Fee Structures'

    def __str__(self):
        return f"{self.class_obj.name} - {self.category.name} ({self.academic_year.name})"


class ParentCredit(models.Model):
    """Tracks overpayment that can either be refunded or carried forward."""

    class Status(models.TextChoices):
        PENDING  = 'PENDING',  'Pending Decision'
        CARRIED  = 'CARRIED',  'Carried Forward'
        REFUNDED = 'REFUNDED', 'Refunded'

    student = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE,
        related_name='credits',
        limit_choices_to={'role': 'STUDENT'}
    )
    amount         = models.DecimalField(max_digits=10, decimal_places=2)
    source_invoice = models.ForeignKey(
        'fees.Invoice', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='credits'
    )
    status      = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decision_at = models.DateTimeField(null=True, blank=True)
    notes       = models.CharField(max_length=255, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.get_full_name()} — Rs. {self.amount} ({self.get_status_display()})"


class Invoice(models.Model):
    class Status(models.TextChoices):
        UNPAID  = 'UNPAID',  'Unpaid'
        PARTIAL = 'PARTIAL', 'Partial'
        PAID    = 'PAID',    'Paid'

    student       = models.ForeignKey(
        User, on_delete=models.CASCADE,
        limit_choices_to={'role': 'STUDENT'}
    )
    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.CASCADE)
    amount_due    = models.DecimalField(max_digits=10, decimal_places=2)
    amount_paid   = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status        = models.CharField(max_length=10, choices=Status.choices, default=Status.UNPAID)
    created_at    = models.DateTimeField(auto_now_add=True)

    # ---------- Helpers ----------
    @property
    def remaining(self):
        """Amount still due on this invoice."""
        r = self.amount_due - self.amount_paid
        return r if r > 0 else 0

    @property
    def remaining_display(self):
        """Human-readable remaining balance."""
        return f"{self.remaining:,.2f}"

    def save(self, *args, **kwargs):
        # Update status
        if self.amount_paid >= self.amount_due:
            self.status = self.Status.PAID
        elif self.amount_paid > 0:
            self.status = self.Status.PARTIAL
        else:
            self.status = self.Status.UNPAID

        # Auto-apply carried credits (only on update)
        if self.pk:
            try:
                credits = ParentCredit.objects.filter(
                    student=self.student,
                    status=ParentCredit.Status.CARRIED,
                ).order_by('created_at')

                remaining = self.amount_due - self.amount_paid
                for credit in credits:
                    if remaining <= 0:
                        break
                    apply_amount = min(credit.amount, remaining)
                    self.amount_paid += apply_amount
                    remaining -= apply_amount
                    credit.amount -= apply_amount
                    if credit.amount <= 0:
                        credit.delete()
                    else:
                        credit.save()

                if self.amount_paid >= self.amount_due:
                    self.status = self.Status.PAID
                elif self.amount_paid > 0:
                    self.status = self.Status.PARTIAL
            except Exception:
                pass

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Invoice #{self.id} - {self.student.get_full_name()} - {self.fee_structure.category.name}"


class StudentFeeRecord(models.Model):
    class Status(models.TextChoices):
        UNPAID = 'UNPAID', 'Unpaid'
        PARTIAL = 'PARTIAL', 'Partial'
        PAID = 'PAID', 'Paid'
        OVERDUE = 'OVERDUE', 'Overdue'

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'STUDENT'},
        related_name='fee_records',
    )
    fee_category = models.ForeignKey(
        FeeCategory,
        on_delete=models.CASCADE,
        related_name='student_records',
    )
    amount_due = models.DecimalField(max_digits=10, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    late_fine = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    due_date = models.DateField()
    paid_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.UNPAID,
    )

    class Meta:
        ordering = ['due_date', 'student__first_name']

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.amount_paid < 0 or self.discount < 0 or self.late_fine < 0:
            raise ValidationError('Paid amount, discount, and late fine cannot be negative.')
        if self.amount_paid > self.amount_due + self.late_fine - self.discount:
            raise ValidationError({'amount_paid': 'Paid amount exceeds the amount owed.'})

    def save(self, *args, **kwargs):
        net_due = max(self.amount_due + self.late_fine - self.discount, 0)
        if self.amount_paid >= net_due:
            self.status = self.Status.PAID
        elif self.amount_paid:
            self.status = self.Status.PARTIAL
        elif self.due_date < timezone.localdate():
            self.status = self.Status.OVERDUE
        else:
            self.status = self.Status.UNPAID
        super().save(*args, **kwargs)


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = 'CASH', 'Cash'
        BANK = 'BANK', 'Bank Transfer'
        CARD = 'CARD', 'Card'
        MOBILE = 'MOBILE', 'Mobile Payment'

    invoice      = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments')
    amount       = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField(default=timezone.now)
    reference    = models.CharField(max_length=100, blank=True)
    receipt_number = models.CharField(max_length=40, unique=True, null=True, blank=True)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.CASH)
    collected_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='collected_fee_payments',
    )

    def __str__(self):
        return f"Payment of {self.amount} for Invoice #{self.invoice.id}"

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = f"PAY-{uuid.uuid4().hex[:12]}"
        super().save(*args, **kwargs)


class StaffSalary(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'

    staff = models.ForeignKey(
        User, on_delete=models.CASCADE,
        limit_choices_to={'role__in': ['TEACHER', 'ACCOUNTANT', 'LIBRARIAN']},
        related_name='salary_records',
    )
    month = models.DateField(help_text='Use the first day of the salary month.')
    basic_salary = models.DecimalField(max_digits=10, decimal_places=2)
    allowances = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    payment_date = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('staff', 'month')
        ordering = ['-month', 'staff__first_name']

    @property
    def net_salary(self):
        return max(
            Decimal('0'),
            self.basic_salary + self.allowances - self.deductions,
        )

    def __str__(self):
        return f"{self.staff.get_full_name()} - {self.month:%B %Y}"


class Expense(models.Model):
    category = models.CharField(max_length=100)
    description = models.TextField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    expense_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=100, blank=True)
    paid_to = models.CharField(max_length=150, blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='recorded_expenses',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-expense_date', '-created_at']

    def __str__(self):
        return f"{self.category} - Rs. {self.amount}"


class Income(models.Model):
    source = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    income_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=100, blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='recorded_income',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-income_date', '-created_at']

    def __str__(self):
        return f"{self.source} - Rs. {self.amount}"


class Fine(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        WAIVED = 'WAIVED', 'Waived'

    student = models.ForeignKey(
        User, on_delete=models.CASCADE,
        limit_choices_to={'role': 'STUDENT'},
        related_name='school_fines',
    )
    reason = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    fine_date = models.DateField(default=timezone.localdate)
    paid_date = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_school_fines',
    )

    class Meta:
        ordering = ['-fine_date', '-pk']

    def __str__(self):
        return f"{self.student.get_full_name()} - {self.reason}"


class FeeDiscount(models.Model):
    class DiscountType(models.TextChoices):
        SCHOLARSHIP = 'SCHOLARSHIP', 'Scholarship'
        DISCOUNT = 'DISCOUNT', 'Discount'

    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name='discounts'
    )
    discount_type = models.CharField(
        max_length=12, choices=DiscountType.choices,
        default=DiscountType.DISCOUNT,
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=255)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_fee_discounts',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_discount_type_display()} - Rs. {self.amount}"


class Supplier(models.Model):
    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Budget(models.Model):
    name = models.CharField(max_length=150)
    fiscal_year = models.CharField(max_length=20)
    category = models.CharField(max_length=100)
    allocated_amount = models.DecimalField(max_digits=12, decimal_places=2)
    spent_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def remaining_amount(self):
        return max(Decimal('0'), self.allocated_amount - self.spent_amount)

    def __str__(self):
        return f"{self.name} - {self.fiscal_year}"
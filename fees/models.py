from django.db import models
from django.utils import timezone
from academics.models import Class, AcademicYear
from accounts.models import User


class FeeCategory(models.Model):
    name = models.CharField(max_length=100)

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


class Payment(models.Model):
    invoice      = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments')
    amount       = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField(default=timezone.now)
    reference    = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"Payment of {self.amount} for Invoice #{self.invoice.id}"
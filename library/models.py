from decimal import Decimal

from django.db import models
from django.db.models import Sum
from django.utils import timezone
from accounts.models import User


class Author(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Publisher(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class BookCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Book categories'

    def __str__(self):
        return self.name


class Book(models.Model):
    CATEGORY_CHOICES = [
        ('ACADEMIC', 'Academic / Textbook'),
        ('BIOGRAPHY', 'Biography'),
        ('FICTION', 'Fiction / Novel'),
        ('SCIENCE', 'Science & Technology'),
        ('HISTORY', 'History & Society'),
        ('OTHER', 'Other'),
    ]

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'

    CLASS_CHOICES = [
        ('1', 'Class 1'), ('2', 'Class 2'), ('3', 'Class 3'), ('4', 'Class 4'),
        ('5', 'Class 5'), ('6', 'Class 6'), ('7', 'Class 7'), ('8', 'Class 8'),
        ('9', 'Class 9'), ('10', 'Class 10'),
    ]

    title = models.CharField(max_length=200)
    author = models.CharField(max_length=100)
    author_obj = models.ForeignKey(
        Author, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='books',
    )
    isbn = models.CharField(max_length=20, unique=True, blank=True, null=True)
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    book_class = models.CharField(max_length=10, choices=CLASS_CHOICES, default='1')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='ACADEMIC')
    category_obj = models.ForeignKey(
        BookCategory, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='books',
    )
    publisher = models.CharField(max_length=100, blank=True)
    publisher_obj = models.ForeignKey(
        Publisher, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='books',
    )
    edition = models.CharField(max_length=50, blank=True)
    publication_year = models.PositiveIntegerField(null=True, blank=True)
    language = models.CharField(max_length=50, blank=True)
    shelf_number = models.CharField(max_length=50, blank=True)
    cover_image = models.ImageField(upload_to='library/covers/', blank=True, null=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if self.pk:
            previous = Book.objects.filter(pk=self.pk).values(
                'total_copies', 'available_copies'
            ).first()
            if previous and self.total_copies != previous['total_copies']:
                difference = self.total_copies - previous['total_copies']
                self.available_copies = max(
                    0,
                    previous['available_copies'] + difference,
                )
        elif not self.pk:
            self.available_copies = self.total_copies
        super().save(*args, **kwargs)

class BookIssue(models.Model):
    class Status(models.TextChoices):
        ISSUED = 'ISSUED', 'Issued'
        RETURNED = 'RETURNED', 'Returned'
        LOST = 'LOST', 'Lost'
        DAMAGED = 'DAMAGED', 'Damaged'

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    student = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role__in': ['STUDENT', 'TEACHER']})
    phone_number = models.CharField(max_length=15, help_text="Contact number")
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ISSUED)
    fine_amount = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    condition_notes = models.TextField(blank=True)
    processed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='processed_library_transactions',
    )
    receipt_number = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_overdue(self):
        return (
            self.status == self.Status.ISSUED
            and self.due_date < timezone.localdate()
        )

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (timezone.localdate() - self.due_date).days

    @property
    def fine_paid_amount(self):
        total = self.payments.filter(status=FinePayment.Status.PAID).aggregate(
            total=Sum('amount')
        )['total']
        return total or Decimal('0')

    @property
    def fine_remaining(self):
        if self.payments.filter(status=FinePayment.Status.WAIVED).exists():
            return Decimal('0')
        return max(Decimal('0'), self.fine_amount - self.fine_paid_amount)

    @property
    def fine_status(self):
        if self.fine_amount <= 0:
            return 'NONE'
        if self.payments.filter(status=FinePayment.Status.WAIVED).exists():
            return 'WAIVED'
        if self.fine_remaining <= 0:
            return 'PAID'
        return 'PENDING'

    def calculate_fine(self, return_date=None):
        return_date = return_date or timezone.localdate()
        if return_date > self.due_date:
            days_late = (return_date - self.due_date).days
            self.fine_amount = Decimal(days_late) * Decimal('10')
        else:
            self.fine_amount = Decimal('0')

    def save(self, *args, **kwargs):
        if self.return_date and self.status == self.Status.ISSUED:
            self.calculate_fine(self.return_date)
            self.status = self.Status.RETURNED
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.book.title} - {self.student.get_full_name()}"


class FinePayment(models.Model):
    class Status(models.TextChoices):
        PAID = 'PAID', 'Paid'
        WAIVED = 'WAIVED', 'Waived'

    class Method(models.TextChoices):
        CASH = 'CASH', 'Cash'
        BANK = 'BANK', 'Bank Transfer'
        OTHER = 'OTHER', 'Other'

    issue = models.ForeignKey(
        BookIssue, on_delete=models.CASCADE, related_name='payments'
    )
    amount = models.DecimalField(max_digits=6, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PAID)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.CASH)
    receipt_number = models.CharField(max_length=30, unique=True)
    paid_at = models.DateTimeField(default=timezone.now)
    paid_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='collected_library_fines',
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-paid_at']

    def __str__(self):
        return f"{self.receipt_number} - Rs. {self.amount}"

    
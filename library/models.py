from django.db import models
from django.utils import timezone
from accounts.models import User

class Book(models.Model):
    CATEGORY_CHOICES = [
        ('ACADEMIC', 'Academic / Textbook'),
        ('BIOGRAPHY', 'Biography'),
        ('FICTION', 'Fiction / Novel'),
        ('SCIENCE', 'Science & Technology'),
        ('HISTORY', 'History & Society'),
        ('OTHER', 'Other'),
    ]

    CLASS_CHOICES = [
        ('1', 'Class 1'), ('2', 'Class 2'), ('3', 'Class 3'), ('4', 'Class 4'),
        ('5', 'Class 5'), ('6', 'Class 6'), ('7', 'Class 7'), ('8', 'Class 8'),
        ('9', 'Class 9'), ('10', 'Class 10'),
    ]

    title = models.CharField(max_length=200)
    author = models.CharField(max_length=100)
    isbn = models.CharField(max_length=20, unique=True, blank=True, null=True)
    total_copies = models.PositiveIntegerField(default=1)
    book_class = models.CharField(max_length=10, choices=CLASS_CHOICES, default='1')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='ACADEMIC')

    def __str__(self):
        return self.title
    
    @property
    def available_copies(self):
        return self.total_copies - self.bookissue_set.filter(status='ISSUED').count()

class BookIssue(models.Model):
    class Status(models.TextChoices):
        ISSUED = 'ISSUED', 'Issued'
        RETURNED = 'RETURNED', 'Returned'

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    student = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role__in': ['STUDENT', 'TEACHER']})
    phone_number = models.CharField(max_length=15, help_text="Contact number")
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ISSUED)
    fine_amount = models.DecimalField(max_digits=6, decimal_places=2, default=0)

    def save(self, *args, **kwargs):
        # 🧠 ALGORITHM: Automatic Fine Calculation (Rs 10 per day)
        if self.return_date and self.due_date:
            if self.return_date > self.due_date:
                days_late = (self.return_date - self.due_date).days
                self.fine_amount = days_late * 10  # Rs. 10 fine per day
                self.status = self.Status.RETURNED
            else:
                self.status = self.Status.RETURNED
                self.fine_amount = 0
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.book.title} - {self.student.get_full_name()}"

    
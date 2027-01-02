from django.db import models
from django.conf import settings
from academics.models import AcademicYear, Grade, Section


def generate_student_roll():
    """Generate sequential roll numbers: A, B, C, ..., Z, AA, AB, ..."""
    # Get the last student's roll number
    last = Student.objects.order_by('-id').first()
    if not last or not last.roll_number:
        return 'A'

    last_roll = last.roll_number
    # Convert "A" → 1, "Z" → 26, "AA" → 27, etc.
    def roll_to_num(roll):
        num = 0
        for char in roll:
            num = num * 26 + (ord(char) - ord('A') + 1)
        return num

    def num_to_roll(num):
        result = ''
        while num > 0:
            num -= 1
            result = chr(num % 26 + ord('A')) + result
            num //= 26
        return result

    try:
        next_num = roll_to_num(last_roll) + 1
        return num_to_roll(next_num)
    except Exception:
        return 'A'


class Student(models.Model):
    user          = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                         related_name='student_profile')
    roll_number   = models.CharField(max_length=20, unique=True, blank=True)
    section       = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='students')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='students')
    grade = models.ForeignKey(
        Grade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
    )
    admission_date = models.DateField(null=True, blank=True)
    guardian_name  = models.CharField(max_length=100, blank=True)
    guardian_phone = models.CharField(max_length=15, blank=True)

    class Meta:
        ordering = ['roll_number']

    def __str__(self):
        return f"{self.roll_number} — {self.user.get_full_name()}"

    @property
    def is_active(self):
        return self.user.is_active

    @property
    def is_blocked(self):
        return self.user.is_currently_blocked()

    def save(self, *args, **kwargs):
        if not self.roll_number:
            self.roll_number = generate_student_roll()
        super().save(*args, **kwargs)
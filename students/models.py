from django.db import models
from django.conf import settings
from academics.models import Section, AcademicYear


class Student(models.Model):
    user          = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                         related_name='student_profile')
    roll_number   = models.CharField(max_length=20, unique=True)
    section       = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='students')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='students')
    admission_date = models.DateField(null=True, blank=True)
    guardian_name  = models.CharField(max_length=100, blank=True)
    guardian_phone = models.CharField(max_length=15, blank=True)

    class Meta:
        ordering = ['roll_number']

    def __str__(self):
        return f"{self.roll_number} — {self.user.get_full_name()}"
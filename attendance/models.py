from django.db import models
from django.conf import settings
from django.utils import timezone
from academics.models import Section, AcademicYear
from teachers.models import Teacher


class StudentAttendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'P', 'Present'
        ABSENT  = 'A', 'Absent'
        LATE    = 'L', 'Late'
        LEAVE   = 'LVE', 'Leave'

    student       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                      related_name='student_attendances',
                                      limit_choices_to={'role': 'STUDENT'})
    section       = models.ForeignKey(Section, on_delete=models.CASCADE,
                                      related_name='attendances')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE,
                                      related_name='student_attendances')
    date          = models.DateField(default=timezone.localdate)
    status        = models.CharField(max_length=3, choices=Status.choices, default=Status.PRESENT)
    remarks       = models.CharField(max_length=200, blank=True)
    marked_by     = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='marked_student_attendances')
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('student', 'date')
        ordering = ['-date', 'student__first_name']
        verbose_name = 'Student Attendance'
        verbose_name_plural = 'Student Attendances'

    def __str__(self):
        return f"{self.student.get_full_name()} — {self.date} — {self.get_status_display()}"


class TeacherAttendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'P', 'Present'
        ABSENT  = 'A', 'Absent'
        LATE    = 'L', 'Late'
        LEAVE   = 'LVE', 'Leave'

    teacher    = models.ForeignKey(Teacher, on_delete=models.CASCADE,
                                   related_name='attendances')
    date       = models.DateField(default=timezone.localdate)
    status     = models.CharField(max_length=3, choices=Status.choices, default=Status.PRESENT)
    remarks    = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('teacher', 'date')
        ordering = ['-date']
        verbose_name = 'Teacher Attendance'
        verbose_name_plural = 'Teacher Attendances'

    def __str__(self):
        return f"{self.teacher.user.get_full_name()} — {self.date} — {self.get_status_display()}"
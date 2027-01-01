from django.db import models
from django.conf import settings
from django.utils import timezone
from academics.models import AcademicYear
from teachers.models import ExamMarkSubmission


class ExamSchedule(models.Model):
    title = models.CharField(max_length=150)
    grade = models.ForeignKey(
        'academics.Class',
        on_delete=models.CASCADE,
        related_name='exam_schedules',
    )
    subject = models.ForeignKey(
        'academics.Subject',
        on_delete=models.CASCADE,
        related_name='exam_schedules',
    )
    exam_date = models.DateField()
    start_time = models.TimeField()
    duration = models.PositiveIntegerField(help_text='Duration in minutes')
    max_marks = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ['exam_date', 'start_time', 'grade__order', 'subject__name']

    def __str__(self):
        return f'{self.title} · {self.grade} · {self.subject}'


class Result(models.Model):
    """One result per student per exam submission (per class-subject & year)."""
    student        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                       related_name='results',
                                       limit_choices_to={'role': 'STUDENT'})
    submission     = models.ForeignKey(ExamMarkSubmission, on_delete=models.CASCADE,
                                       related_name='results')
    academic_year  = models.ForeignKey(AcademicYear, on_delete=models.CASCADE,
                                       related_name='results')
    total_marks    = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    obtained_marks = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    percentage     = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    grade          = models.CharField(max_length=3, blank=True)
    is_pass        = models.BooleanField(default=True)
    is_published   = models.BooleanField(default=False)
    published_at   = models.DateTimeField(null=True, blank=True)
    published_by   = models.ForeignKey(settings.AUTH_USER_MODEL,
                                       on_delete=models.SET_NULL,
                                       null=True, blank=True,
                                       related_name='published_results')
    created_at     = models.DateTimeField(auto_now_add=True)
    updated_at     = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('student', 'submission')
        ordering = ['-created_at']
        verbose_name = 'Result'
        verbose_name_plural = 'Results'

    def __str__(self):
        return f"{self.student.get_full_name()} · {self.submission.exam_name} · {self.grade}"

    def calculate(self):
        """Recalculate percentage, grade, pass based on exam marks."""
        marks = self.submission.marks.filter(student=self.student).first()
        if not marks:
            self.obtained_marks = 0
        else:
            self.obtained_marks = 0 if marks.is_absent else marks.marks

        self.total_marks = self.submission.class_subject.full_marks
        self.percentage = (self.obtained_marks / self.total_marks * 100) if self.total_marks else 0
        self.grade = _grade_from_percentage(self.percentage)
        self.is_pass = self.obtained_marks >= self.submission.class_subject.pass_marks

    def publish(self, published_by=None):
        self.is_published = True
        self.published_at = timezone.now()
        if published_by is not None:
            self.published_by = published_by
            self.save(update_fields=['is_published', 'published_at', 'published_by'])
        else:
            self.save(update_fields=['is_published', 'published_at'])

    def save(self, *args, **kwargs):
        if not self.grade:
            self.calculate()
        super().save(*args, **kwargs)


def _grade_from_percentage(pct):
    if pct >= 90: return 'A+'
    if pct >= 80: return 'A'
    if pct >= 70: return 'B+'
    if pct >= 60: return 'B'
    if pct >= 50: return 'C'
    if pct >= 40: return 'D'
    return 'F'
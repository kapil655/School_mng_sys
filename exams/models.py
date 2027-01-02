from django.db import models
from django.conf import settings
from django.utils import timezone
from academics.models import AcademicYear, Grade
from teachers.models import ExamMarkSubmission


class Marks(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'STUDENT'},
        related_name='subject_marks',
    )
    subject = models.ForeignKey(
        'academics.Subject',
        on_delete=models.CASCADE,
        related_name='marks',
    )
    exam_name = models.CharField(max_length=150)
    marks_obtained = models.DecimalField(max_digits=8, decimal_places=2)
    max_marks = models.DecimalField(max_digits=8, decimal_places=2)
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='published_subject_marks',
    )

    class Meta:
        ordering = ['student__first_name', 'exam_name', 'subject__name']
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'subject', 'exam_name'],
                name='unique_student_subject_exam_mark',
            ),
        ]

    def __str__(self):
        return f'{self.student.get_full_name()} · {self.exam_name} · {self.subject}'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.marks_obtained < 0:
            raise ValidationError({'marks_obtained': 'Marks cannot be negative.'})
        if self.max_marks <= 0:
            raise ValidationError({'max_marks': 'Maximum marks must be greater than zero.'})
        if self.marks_obtained > self.max_marks:
            raise ValidationError({'marks_obtained': 'Marks cannot exceed the maximum.'})


class ExamSchedule(models.Model):
    title = models.CharField(max_length=150)
    grade = models.ForeignKey(
        Grade,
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
        ordering = ['exam_date', 'start_time', 'grade__grade_number', 'subject__name']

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
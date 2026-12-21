from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone

from academics.models import ClassSubject


# ============================================================
# TEACHER PROFILE
# ============================================================
class Teacher(models.Model):
    user             = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='teacher')
    employee_id      = models.CharField(max_length=30, unique=True)
    qualification    = models.CharField(max_length=100, blank=True)
    joining_date     = models.DateField(default=timezone.now)
    assigned_classes = models.ManyToManyField(ClassSubject, blank=True,
                                              related_name='teachers',
                                              help_text="Class-Subjects this teacher teaches")

    class Meta:
        ordering = ['employee_id']

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.employee_id})"


# ============================================================
# GRADE (term grade per subject)
# ============================================================
class Grade(models.Model):
    class Term(models.TextChoices):
        TERM1 = 'TERM1', 'Term 1'
        TERM2 = 'TERM2', 'Term 2'
        FINAL = 'FINAL', 'Final'

    student       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                      related_name='grades',
                                      limit_choices_to={'role': 'STUDENT'})
    class_subject = models.ForeignKey(ClassSubject, on_delete=models.CASCADE, related_name='grades')
    term          = models.CharField(max_length=10, choices=Term.choices, default=Term.TERM1)
    grade         = models.CharField(max_length=3)
    remarks       = models.TextField(blank=True)
    created_by    = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True,
                                      related_name='grades_given')
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'class_subject', 'term')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.get_full_name()} · {self.class_subject} · {self.term}"

    @property
    def grade_display(self):
        """Convert numeric grade to letter, or return letter as-is."""
        try:
            n = float(self.grade)
            if n >= 90: return 'A+'
            if n >= 80: return 'A'
            if n >= 70: return 'B+'
            if n >= 60: return 'B'
            if n >= 50: return 'C'
            if n >= 40: return 'D'
            return 'F'
        except (ValueError, TypeError):
            return self.grade


# ============================================================
# FEEDBACK
# ============================================================
class Feedback(models.Model):
    student       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                      related_name='feedbacks',
                                      limit_choices_to={'role': 'STUDENT'})
    teacher       = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='feedbacks')
    class_subject = models.ForeignKey(ClassSubject, on_delete=models.CASCADE, related_name='feedbacks')
    title         = models.CharField(max_length=120)
    message       = models.TextField()
    is_positive   = models.BooleanField(default=True)
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} → {self.student.get_full_name()}"


# ============================================================
# HOMEWORK
# ============================================================
class Homework(models.Model):
    class_subject = models.ForeignKey(ClassSubject, on_delete=models.CASCADE, related_name='homeworks')
    teacher       = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='homeworks')
    title         = models.CharField(max_length=150)
    description   = models.TextField()
    assigned_on   = models.DateField(default=timezone.now)
    due_date      = models.DateField()
    attachment    = models.FileField(upload_to='homework/', null=True, blank=True)
    is_active     = models.BooleanField(default=True)

    class Meta:
        ordering = ['-assigned_on']

    def __str__(self):
        return self.title


# ============================================================
# TEST (with term)
# ============================================================
class Test(models.Model):
    class Term(models.TextChoices):
        FIRST_TERM  = 'FIRST_TERM',  'First Term'
        SECOND_TERM = 'SECOND_TERM', 'Second Term'
        FINAL       = 'FINAL',       'Final'
        UNIT_TEST   = 'UNIT_TEST',   'Unit Test'

    class_subject = models.ForeignKey(ClassSubject, on_delete=models.CASCADE, related_name='tests')
    teacher       = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='tests')
    title         = models.CharField(max_length=150)
    term          = models.CharField(max_length=15, choices=Term.choices, default=Term.FIRST_TERM)
    date          = models.DateField(default=timezone.now)
    full_marks    = models.PositiveIntegerField(default=20, validators=[MinValueValidator(1)])
    pass_marks    = models.PositiveIntegerField(default=8)
    description   = models.TextField(blank=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.title} ({self.class_subject})"


# ============================================================
# TEST MARKS
# ============================================================
class TestMark(models.Model):
    test    = models.ForeignKey(Test, on_delete=models.CASCADE, related_name='marks')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='test_marks',
                                limit_choices_to={'role': 'STUDENT'})
    marks   = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = ('test', 'student')

    def __str__(self):
        return f"{self.student.get_full_name()} – {self.test.title}: {self.marks}"

    @property
    def percentage(self):
        if self.test and self.test.full_marks:
            return round(float(self.marks) / float(self.test.full_marks) * 100, 1)
        return 0

    @property
    def is_pass(self):
        return self.marks >= self.test.pass_marks


# ============================================================
# EXAM MARK SUBMISSION (teacher → admin)
# ============================================================
class ExamMarkSubmission(models.Model):
    class Status(models.TextChoices):
        DRAFT     = 'DRAFT',     'Draft'
        SUBMITTED = 'SUBMITTED', 'Submitted to Admin'
        APPROVED  = 'APPROVED',  'Approved'
        REJECTED  = 'REJECTED',  'Rejected'

    class_subject = models.ForeignKey(ClassSubject, on_delete=models.CASCADE, related_name='exam_submissions')
    teacher       = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='exam_submissions')
    academic_year = models.ForeignKey('academics.AcademicYear', on_delete=models.CASCADE,
                                      related_name='exam_submissions')
    exam_name     = models.CharField(max_length=100)
    status        = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    submitted_at  = models.DateTimeField(null=True, blank=True)
    admin_remarks = models.TextField(blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('class_subject', 'exam_name', 'academic_year')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.exam_name} · {self.class_subject} · {self.get_status_display()}"


# ============================================================
# EXAM MARKS (per student, per submission)
# ============================================================
class ExamMark(models.Model):
    submission = models.ForeignKey(ExamMarkSubmission, on_delete=models.CASCADE, related_name='marks')
    student    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name='exam_marks',
                                   limit_choices_to={'role': 'STUDENT'})
    marks      = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    is_absent  = models.BooleanField(default=False)

    class Meta:
        unique_together = ('submission', 'student')

    def __str__(self):
        return f"{self.student.get_full_name()} → {self.marks}"
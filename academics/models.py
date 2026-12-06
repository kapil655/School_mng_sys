from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class AcademicYear(models.Model):
    name       = models.CharField(max_length=20, unique=True)   # e.g. "2024-2025"
    start_date = models.DateField()
    end_date   = models.DateField()
    is_current = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Academic Year'
        verbose_name_plural = 'Academic Years'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.is_current:
            AcademicYear.objects.exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)


class Class(models.Model):
    """e.g. Class 1, Class 2, ... Class 12"""
    name       = models.CharField(max_length=50, unique=True)
    code       = models.CharField(max_length=20, blank=True)
    order      = models.PositiveIntegerField(default=0, help_text="For sorting")
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name_plural = 'Classes'

    def __str__(self):
        return self.name


class Section(models.Model):
    """e.g. A, B, C — belongs to a class"""
    name = models.CharField(max_length=20)         # A, B, C
    class_obj = models.ForeignKey(
        Class, on_delete=models.CASCADE, related_name='sections'
    )
    capacity = models.PositiveIntegerField(default=40)
    room_no  = models.CharField(max_length=20, blank=True)

    class Meta:
        unique_together = ('name', 'class_obj')
        ordering = ['class_obj__order', 'name']

    def __str__(self):
        return f"{self.class_obj.name} - {self.name}"


class Subject(models.Model):
    name        = models.CharField(max_length=100)
    code        = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    is_elective = models.BooleanField(default=False)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class ClassSubject(models.Model):
    """Mapping: which subject is taught in which class"""
    class_obj      = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='class_subjects')
    subject        = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='class_subjects')
    academic_year  = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='class_subjects')
    full_marks     = models.PositiveIntegerField(default=100, validators=[MinValueValidator(1), MaxValueValidator(500)])
    pass_marks     = models.PositiveIntegerField(default=40)
    is_optional    = models.BooleanField(default=False)

    class Meta:
        unique_together = ('class_obj', 'subject', 'academic_year')
        ordering = ['class_obj__order', 'subject__name']

    def __str__(self):
        return f"{self.class_obj.name} · {self.subject.name} · {self.academic_year.name}"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.pass_marks and self.full_marks and self.pass_marks > self.full_marks:
            raise ValidationError({'pass_marks': 'Pass marks cannot exceed full marks.'})
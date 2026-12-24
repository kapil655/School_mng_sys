from datetime import timedelta

from django.db import models, transaction
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class AcademicYear(models.Model):
    name       = models.CharField(max_length=20, unique=True)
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

    @classmethod
    def get_current(cls, today=None):
        today = today or timezone.localdate()

        current = cls.objects.filter(
            start_date__lte=today,
            end_date__gte=today,
        ).order_by('-start_date').first()
        if current:
            cls.objects.exclude(pk=current.pk).update(is_current=False)
            if not current.is_current:
                cls.objects.filter(pk=current.pk).update(is_current=True)
                current.is_current = True
            return current

        with transaction.atomic():
            latest = cls.objects.select_for_update().filter(
                end_date__lt=today
            ).order_by('-end_date').first()

            if not latest:
                return cls.objects.filter(is_current=True).first()

            while latest.end_date < today:
                next_start = latest.end_date + timedelta(days=1)
                next_end = next_start.replace(
                    year=next_start.year + 1
                ) - timedelta(days=1)
                name = f"{next_start.year}-{next_end.year}"

                next_year, _ = cls.objects.get_or_create(
                    name=name,
                    defaults={
                        'start_date': next_start,
                        'end_date': next_end,
                        'is_current': True,
                    },
                )
                latest = next_year

            cls.objects.exclude(pk=latest.pk).update(is_current=False)
            cls.objects.filter(pk=latest.pk).update(is_current=True)
            latest.is_current = True
            return latest

    def save(self, *args, **kwargs):
        if self.is_current:
            AcademicYear.objects.exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)


class Class(models.Model):
    name        = models.CharField(max_length=50, unique=True)
    code        = models.CharField(max_length=20, blank=True)
    order       = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name_plural = 'Classes'

    def __str__(self):
        return self.name


class Section(models.Model):
    name      = models.CharField(max_length=20)
    class_obj = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='sections')
    capacity  = models.PositiveIntegerField(default=40)
    room_no   = models.CharField(max_length=20, blank=True)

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
    class_obj     = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='class_subjects')
    subject       = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='class_subjects')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='class_subjects')
    full_marks    = models.PositiveIntegerField(default=100, validators=[MinValueValidator(1), MaxValueValidator(500)])
    pass_marks    = models.PositiveIntegerField(default=40)
    is_optional   = models.BooleanField(default=False)

    class Meta:
        unique_together = ('class_obj', 'subject', 'academic_year')
        ordering = ['class_obj__order', 'subject__name']

    def __str__(self):
        return f"{self.class_obj.name} · {self.subject.name} · {self.academic_year.name}"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.pass_marks and self.full_marks and self.pass_marks > self.full_marks:
            raise ValidationError({'pass_marks': 'Pass marks cannot exceed full marks.'})
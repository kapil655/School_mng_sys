from datetime import timedelta

from django.db import models, transaction
from django.db.models.signals import m2m_changed
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.dispatch import receiver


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


class Grade(models.Model):
    grade_number = models.PositiveSmallIntegerField(
        unique=True,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    sections = models.ManyToManyField(
        'academics.Section',
        blank=True,
        related_name='curriculum_grades',
    )

    class Meta:
        ordering = ['grade_number']

    def __str__(self):
        return f'Grade {self.grade_number}'

    def clean(self):
        super().clean()
        if not 1 <= self.grade_number <= 12:
            raise ValidationError({'grade_number': 'Grade number must be from 1 to 12.'})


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
    class Stream(models.TextChoices):
        SCIENCE = 'SCIENCE', 'Science'
        MANAGEMENT = 'MANAGEMENT', 'Management'
        HUMANITIES = 'HUMANITIES', 'Humanities'
        LAW = 'LAW', 'Law'

    name        = models.CharField(max_length=100)
    code        = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    is_elective = models.BooleanField(default=False)
    grades      = models.ManyToManyField(Grade, blank=True, related_name='subjects')
    is_compulsory = models.BooleanField(default=True)
    stream      = models.CharField(max_length=12, choices=Stream.choices, null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"

    def clean(self):
        super().clean()
        if self.pk and self.is_elective:
            self.validate_elective_grades(self.grades.all())

    @staticmethod
    def validate_elective_grades(grades):
        invalid_grades = grades.filter(grade_number__lte=8)
        if invalid_grades.exists():
            numbers = ', '.join(
                str(number) for number in invalid_grades.values_list(
                    'grade_number', flat=True
                )
            )
            raise ValidationError(
                f'Elective subjects cannot be assigned to grades below 9 '
                f'(selected: {numbers}).'
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        if self.is_elective:
            self.is_compulsory = False
        super().save(*args, **kwargs)


@receiver(m2m_changed, sender=Subject.grades.through)
def validate_subject_grade_assignment(sender, instance, action, pk_set, **kwargs):
    if action == 'pre_add' and instance.is_elective and pk_set:
        invalid = Grade.objects.filter(
            pk__in=pk_set,
            grade_number__lte=8,
        )
        if invalid.exists():
            numbers = ', '.join(
                str(number) for number in invalid.values_list(
                    'grade_number', flat=True
                )
            )
            raise ValidationError(
                f'Elective subjects cannot be assigned to grades below 9 '
                f'(selected: {numbers}).'
            )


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
        super().clean()
        if self.pass_marks and self.full_marks and self.pass_marks > self.full_marks:
            raise ValidationError({'pass_marks': 'Pass marks cannot exceed full marks.'})


class TeacherAssignment(models.Model):
    teacher = models.ForeignKey(
        'teachers.Teacher',
        on_delete=models.CASCADE,
        related_name='grade_assignments',
    )
    grade = models.ForeignKey(
        Grade,
        on_delete=models.CASCADE,
        related_name='teacher_assignments',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='teacher_assignments',
    )

    class Meta:
        unique_together = ('teacher', 'grade', 'subject')
        ordering = ['grade__grade_number', 'subject__name']

    def __str__(self):
        return f'{self.teacher} · {self.grade} · {self.subject}'

    def clean(self):
        if self.grade_id and self.subject_id and not self.subject.grades.filter(
            pk=self.grade_id
        ).exists():
            raise ValidationError({
                'subject': 'This subject is not offered in the selected grade.'
            })
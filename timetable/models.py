from django.db import models
from django.core.exceptions import ValidationError
from academics.models import Class, Section, Subject, AcademicYear
from teachers.models import Teacher

class Period(models.Model):
    name = models.CharField(max_length=50)
    start_time = models.TimeField()
    end_time = models.TimeField()
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']
    def __str__(self):
        return f"{self.name} ({self.start_time.strftime('%H:%M')} - {self.end_time.strftime('%H:%M')})"

class TimetableEntry(models.Model):
    class Day(models.TextChoices):
        MON = 'MON', 'Monday'
        TUE = 'TUE', 'Tuesday'
        WED = 'WED', 'Wednesday'
        THU = 'THU', 'Thursday'
        FRI = 'FRI', 'Friday'

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE)
    class_obj = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='timetable_entries')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetable_entries')
    day = models.CharField(max_length=3, choices=Day.choices)
    period = models.ForeignKey(Period, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ('academic_year', 'section', 'day', 'period')
        ordering = ['day', 'period__order']

    def __str__(self):
        return f"{self.section} | {self.get_day_display()} | {self.period.name} | {self.subject.name}"

    def clean(self):
        """Ensure a teacher cannot be double-booked for the same day and period."""
        if self.teacher and self.day and self.period and self.academic_year:
            # Check if this teacher is already assigned to another class at this exact time
            conflict = TimetableEntry.objects.filter(
                academic_year=self.academic_year,
                teacher=self.teacher,
                day=self.day,
                period=self.period
            ).exclude(pk=self.pk) # Exclude current entry if editing

            if conflict.exists():
                raise ValidationError(
                    f"Conflict: {self.teacher.user.get_full_name()} is already teaching "
                    f"{conflict.first().subject.name} in {conflict.first().section} "
                    f"on {self.get_day_display()} during {self.period.name}."
                )
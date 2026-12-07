from django.db import models
from academics.models import Class, Section, Subject, AcademicYear
from teachers.models import Teacher
from accounts.models import User

class Period(models.Model):
    name = models.CharField(max_length=50) # e.g., "Period 1"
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
        SAT = 'SAT', 'Saturday'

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
from django.db import models
from django.utils import timezone
from academics.models import Class, Grade, Section, Subject, AcademicYear
from teachers.models import Teacher


class Period(models.Model):
    class Day(models.TextChoices):
        MON = 'MON', 'Monday'
        TUE = 'TUE', 'Tuesday'
        WED = 'WED', 'Wednesday'
        THU = 'THU', 'Thursday'
        FRI = 'FRI', 'Friday'

    name          = models.CharField(max_length=50)
    start_time    = models.TimeField()
    end_time      = models.TimeField()
    order         = models.PositiveIntegerField(default=0)
    period_no     = models.PositiveIntegerField(default=1)
    
    # 🚨 NEW: Scheduling fields
    class_obj     = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='periods', null=True, blank=True)
    grade         = models.ForeignKey(Grade, on_delete=models.SET_NULL, null=True, blank=True, related_name='periods')
    section       = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='periods', null=True, blank=True)
    subject       = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='periods', null=True, blank=True)
    teacher       = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True, related_name='periods')
    day           = models.CharField(max_length=3, choices=Day.choices, default=Day.MON)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, null=True, blank=True)
    is_notified   = models.BooleanField(default=False, help_text="True once teacher has been notified")

    class Meta:
        ordering = ['order']
        unique_together = ('academic_year', 'section', 'day', 'order')

    def __str__(self):
        return f"{self.name} - {self.subject.name if self.subject else 'N/A'}"

    def save(self, *args, **kwargs):
        if self.period_no:
            self.order = self.period_no
        elif self.order:
            self.period_no = self.order
        if self.grade_id and not self.class_obj_id:
            self.class_obj = Class.objects.filter(
                order=self.grade.grade_number
            ).first()
        super().save(*args, **kwargs)


class TimetableEntry(models.Model):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE)
    class_obj     = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='timetable_entries')
    section       = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetable_entries')
    day           = models.CharField(max_length=3, choices=Period.Day.choices)
    period        = models.ForeignKey(Period, on_delete=models.CASCADE)
    subject       = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher       = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ('academic_year', 'section', 'day', 'period')
        ordering = ['day', 'period__order']

    def __str__(self):
        return f"{self.section} | {self.get_day_display()} | {self.period.name}"
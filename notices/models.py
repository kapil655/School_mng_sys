from django.conf import settings
from django.db import models
from django.utils import timezone
from academics.models import Class

class Notice(models.Model):
    class Audience(models.TextChoices):
        ALL = 'ALL', 'Everyone'
        TEACHERS = 'TEACHERS', 'Teachers Only'
        STUDENTS = 'STUDENTS', 'Students Only'

    title = models.CharField(max_length=200)
    content = models.TextField()
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.ALL)
    date_posted = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    target_grade = models.ForeignKey(
        Class,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notices',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_notices',
    )
    expires_at = models.DateTimeField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ['-date_posted']

    def __str__(self):
        return self.title


class SchoolEvent(models.Model):
    class EventType(models.TextChoices):
        HOLIDAY = 'HOLIDAY', 'Holiday'
        EXAM = 'EXAM', 'Exam'
        EVENT = 'EVENT', 'Event'

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    event_date = models.DateField()
    event_type = models.CharField(
        max_length=10,
        choices=EventType.choices,
        default=EventType.EVENT,
    )

    class Meta:
        ordering = ['event_date', 'title']

    def __str__(self):
        return f'{self.title} · {self.event_date}'
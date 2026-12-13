from django.urls import reverse

from .models import Notification


def create_notification(recipient, title, message, category='GENERAL', url=''):
    if not recipient:
        return None
    return Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        category=category,
        url=url,
    )


def notify_student_and_parents(student_user, title, message, category='GENERAL', url=''):
    recipients = [student_user]
    try:
        for parent in student_user.student_profile.parents.select_related('user'):
            recipients.append(parent.user)
    except Exception:
        pass

    for recipient in dict.fromkeys(recipients):
        create_notification(
            recipient,
            title,
            message,
            category,
            url,
        )

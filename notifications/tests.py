from django.test import TestCase

from accounts.models import User
from notifications.models import Notification


class NotificationTests(TestCase):
    def test_notification_mark_read(self):
        user = User.objects.create_user(
            email='notify@example.com',
            password='TestPass123!',
            first_name='Notify',
        )
        notification = Notification.objects.create(
            recipient=user,
            title='Test',
            message='Test notification',
        )
        notification.mark_read()
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertIsNotNone(notification.read_at)

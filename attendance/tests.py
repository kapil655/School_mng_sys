from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class StudentAttendanceListPermissionTests(TestCase):
    def test_anonymous_user_is_sent_to_login(self):
        response = self.client.get(reverse('attendance:student_list'))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('attendance:student_list')}",
            fetch_redirect_response=False,
        )

    def test_student_is_redirected_to_dashboard(self):
        student = User.objects.create_user(
            email='attendance-student@example.com',
            password='test-password',
            first_name='Attendance',
            role='STUDENT',
        )
        self.client.force_login(student)

        response = self.client.get(reverse('attendance:student_list'))

        self.assertRedirects(
            response,
            reverse('accounts:dashboard'),
            fetch_redirect_response=False,
        )

    def test_admin_can_open_student_attendance_list(self):
        admin = User.objects.create_user(
            email='attendance-admin@example.com',
            password='test-password',
            first_name='Attendance',
            role='ADMIN',
        )
        self.client.force_login(admin)

        response = self.client.get(reverse('attendance:student_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Student Attendance')
        self.assertNotContains(response, 'Overall Attendance')

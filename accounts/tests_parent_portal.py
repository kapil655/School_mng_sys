from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile, User
from students.models import Student


class ParentPortalTests(TestCase):
    def setUp(self):
        self.parent = User.objects.create_user(
            email='parent@example.com',
            password='TestPass123!',
            first_name='Parent',
            role='PARENT',
        )
        self.student_user = User.objects.create_user(
            email='student@example.com',
            password='TestPass123!',
            first_name='Student',
            role='STUDENT',
        )
        self.student = Student.objects.get(user=self.student_user)
        self.profile = Profile.objects.get(user=self.parent)
        self.profile.child = self.student_user
        self.profile.save()

    def test_parent_dashboard_lists_linked_child(self):
        self.client.force_login(self.parent)
        response = self.client.get(reverse('accounts:parent_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Student')

    def test_parent_attendance_uses_linked_child(self):
        other_user = User.objects.create_user(
            email='other@example.com',
            password='TestPass123!',
            first_name='Other',
            role='STUDENT',
        )
        other_student = Student.objects.get(user=other_user)
        self.client.force_login(self.parent)
        response = self.client.get(
            reverse('accounts:parent_attendance')
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.student_user.get_full_name())
        self.assertNotContains(response, other_student.user.get_full_name())

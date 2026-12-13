from django.test import TestCase
from django.urls import reverse

from accounts.models import ParentProfile, User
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
        self.profile = ParentProfile.objects.get(user=self.parent)
        self.profile.children.add(self.student)

    def test_parent_dashboard_lists_linked_child(self):
        self.client.force_login(self.parent)
        response = self.client.get(reverse('accounts:parent_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Student')

    def test_parent_cannot_open_unlinked_child_attendance(self):
        other_user = User.objects.create_user(
            email='other@example.com',
            password='TestPass123!',
            first_name='Other',
            role='STUDENT',
        )
        other_student = Student.objects.get(user=other_user)
        self.client.force_login(self.parent)
        response = self.client.get(
            reverse('accounts:parent_child_attendance', args=[other_student.pk])
        )
        self.assertEqual(response.status_code, 404)

from datetime import date

from django.test import TestCase
from django.urls import reverse

from academics.models import AcademicYear, Class, Section
from accounts.models import Profile, User
from students.models import Student


class RegistrationTests(TestCase):
    def setUp(self):
        self.academic_year = AcademicYear.objects.create(
            name='2026-2027',
            start_date=date(2026, 7, 1),
            end_date=date(2027, 6, 30),
            is_current=True,
        )
        self.class_obj = Class.objects.create(name='Class 1', order=1)
        Section.objects.create(name='A', class_obj=self.class_obj)

    def test_student_registration_creates_records_and_can_log_in(self):
        response = self.client.post(reverse('accounts:register'), {
            'first_name': 'Test',
            'last_name': 'Student',
            'email': 'student-registration@example.com',
            'phone': '',
            'role': 'STUDENT',
            'password1': 'RegistrationPass!123',
            'password2': 'RegistrationPass!123',
            'class_obj': str(self.class_obj.pk),
            'elective_subject': '',
            'child': '',
            'teacher_class': '',
            'teacher_subject': '',
        })

        self.assertRedirects(response, reverse('accounts:login'), fetch_redirect_response=False)
        user = User.objects.get(email='student-registration@example.com')
        self.assertEqual(user.role, 'STUDENT')
        self.assertTrue(Profile.objects.filter(user=user).exists())
        student = Student.objects.get(user=user)
        self.assertEqual(student.section.class_obj, self.class_obj)
        self.assertEqual(student.academic_year, self.academic_year)

        login_response = self.client.post(reverse('accounts:login'), {
            'username': user.email,
            'password': 'RegistrationPass!123',
        })
        self.assertRedirects(
            login_response,
            reverse('accounts:dashboard'),
            fetch_redirect_response=False,
        )

    def test_parent_registration_links_selected_child(self):
        child = User.objects.create_user(
            email='registration-child@example.com',
            password='RegistrationPass!123',
            first_name='Child',
            role='STUDENT',
        )

        response = self.client.post(reverse('accounts:register'), {
            'first_name': 'Test',
            'last_name': 'Parent',
            'email': 'parent-registration@example.com',
            'phone': '',
            'role': 'PARENT',
            'password1': 'RegistrationPass!123',
            'password2': 'RegistrationPass!123',
            'class_obj': '',
            'elective_subject': '',
            'child': str(child.pk),
            'teacher_class': '',
            'teacher_subject': '',
        })

        self.assertRedirects(response, reverse('accounts:login'), fetch_redirect_response=False)
        parent = User.objects.get(email='parent-registration@example.com')
        self.assertEqual(Profile.objects.get(user=parent).child, child)


class LoginTests(TestCase):
    def test_invalid_login_displays_non_field_error(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'missing-user@example.com',
            'password': 'WrongPassword!123',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'Please enter a correct email and password',
        )

from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import AcademicYear, Class, Section
from accounts.models import User
from students.models import Student
from teachers.models import Teacher


class DashboardCardCrudTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email='cards-admin@example.com',
            password='AdminPass!123',
            first_name='Admin',
            role='ADMIN',
        )
        self.client.force_login(self.admin)

    def test_dashboard_contains_teacher_and_student_cards(self):
        response = self.client.get(reverse('accounts:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('accounts:manage_teachers'))
        self.assertContains(response, reverse('accounts:all_grades'))
        self.assertContains(response, reverse('accounts:all_homework'))
        self.assertContains(response, reverse('accounts:all_tests'))
        self.assertContains(response, reverse('accounts:manage_students'))
        self.assertContains(response, reverse('accounts:add_student'))

    def test_add_student_view_creates_user_and_profile(self):
        academic_year = AcademicYear.objects.create(
            name='2026-2027',
            start_date=date(2026, 7, 1),
            end_date=date(2027, 6, 30),
            is_current=True,
        )
        class_obj = Class.objects.create(name='Class 5', order=5)
        section = Section.objects.create(name='A', class_obj=class_obj)

        response = self.client.post(reverse('accounts:add_student'), {
            'first_name': 'New',
            'last_name': 'Student',
            'email': 'new-student@example.com',
            'phone': '',
            'password': 'StudentPass!123',
            'section': str(section.pk),
            'academic_year': str(academic_year.pk),
            'roll_number': 'R-101',
            'admission_date': '2026-07-01',
            'guardian_name': 'Guardian',
            'guardian_phone': '555123456',
            'is_active': 'on',
        })

        self.assertRedirects(
            response,
            reverse('accounts:manage_students'),
            fetch_redirect_response=False,
        )
        student = Student.objects.get(user__email='new-student@example.com')
        self.assertEqual(student.roll_number, 'R-101')
        self.assertEqual(student.section, section)

    def test_add_teacher_view_creates_user_and_profile(self):
        response = self.client.post(reverse('accounts:add_teacher'), {
            'first_name': 'New',
            'last_name': 'Teacher',
            'email': 'new-teacher@example.com',
            'phone': '',
            'password': 'TeacherPass!123',
            'employee_id': 'T-NEW-001',
            'qualification': 'M.Ed.',
            'joining_date': '2026-07-01',
            'assigned_classes': [],
        })

        self.assertRedirects(
            response,
            reverse('accounts:manage_teachers'),
            fetch_redirect_response=False,
        )
        teacher = Teacher.objects.get(user__email='new-teacher@example.com')
        self.assertEqual(teacher.employee_id, 'T-NEW-001')
        self.assertTrue(teacher.user.is_active)

    def test_block_student_supports_temporary_duration(self):
        user = User.objects.create_user(
            email='blocked-student@example.com',
            password='StudentPass!123',
            first_name='Blocked',
            role='STUDENT',
        )
        student = Student.objects.get(user=user)
        before = timezone.now()

        response = self.client.post(reverse('accounts:block_student', args=[student.pk]), {
            'unit': 'days',
            'duration': '2',
            'reason': 'Test block',
        })

        self.assertRedirects(
            response,
            reverse('accounts:manage_students'),
            fetch_redirect_response=False,
        )
        user.refresh_from_db()
        self.assertTrue(user.is_blocked)
        self.assertGreater(user.blocked_until, before + timedelta(days=1))

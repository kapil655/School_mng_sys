import json
from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import AcademicYear, Class, ClassSubject, Section, Subject
from accounts.models import Profile, User
from accounts.forms import get_teacher_class_subjects
from accounts.views import _build_cs_data_json
from students.models import Student
from teachers.models import ExamMarkSubmission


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

    def test_teacher_subjects_fall_back_to_latest_year_mapping(self):
        old_year = AcademicYear.objects.create(
            name='2025-2026',
            start_date=date(2025, 7, 1),
            end_date=date(2026, 6, 30),
            is_current=False,
        )
        class_obj = Class.objects.create(name='Class 10', order=10)
        subject = Subject.objects.create(name='Mathematics', code='MATH10')
        old_mapping = ClassSubject.objects.create(
            class_obj=class_obj,
            subject=subject,
            academic_year=old_year,
        )

        mappings = get_teacher_class_subjects()
        subject_data = json.loads(_build_cs_data_json())
        endpoint_response = self.client.get(
            reverse('accounts:teacher_subjects_api'),
            {'class_id': class_obj.pk},
        )

        self.assertIn(old_mapping, mappings)
        self.assertIn(
            class_obj.pk,
            [item['class_id'] for item in subject_data],
        )
        self.assertEqual(endpoint_response.status_code, 200)
        self.assertEqual(
            endpoint_response.json()['subjects'][0]['id'],
            old_mapping.pk,
        )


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


class AdminDashboardTests(TestCase):
    def test_stat_cards_link_to_their_management_pages(self):
        admin = User.objects.create_user(
            email='admin-links@example.com',
            password='AdminPass!123',
            first_name='Admin',
            role='ADMIN',
        )

        self.client.force_login(admin)
        response = self.client.get(reverse('accounts:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'href="{reverse("accounts:user_list")}?role=STUDENT"',
        )
        self.assertContains(
            response,
            f'href="{reverse("accounts:user_list")}?role=TEACHER"',
        )
        self.assertContains(
            response,
            f'href="{reverse("accounts:user_list")}?role=PARENT"',
        )
        self.assertContains(
            response,
            f'href="{reverse("academics:class_list")}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("academics:subject_list")}"',
        )
        today = response.context['today'].strftime('%Y-%m-%d')
        self.assertContains(
            response,
            f'href="{reverse("attendance:student_list")}?date={today}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("attendance:teacher_list")}?date={today}"',
        )

    def test_student_count_uses_enrolled_student_profiles(self):
        admin = User.objects.create_user(
            email='admin-count@example.com',
            password='AdminPass!123',
            first_name='Admin',
            role='ADMIN',
        )
        student_users = [
            User.objects.create_user(
                email=f'enrolled-{index}@example.com',
                password='StudentPass!123',
                first_name=f'Student {index}',
                role='STUDENT',
            )
            for index in range(6)
        ]
        for student_user in student_users[1:]:
            student_user.student_profile.delete()

        self.client.force_login(admin)
        response = self.client.get(reverse('accounts:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_students'], 1)

    def test_pending_submission_has_direct_approve_action(self):
        admin = User.objects.create_user(
            email='admin-dashboard@example.com',
            password='AdminPass!123',
            first_name='Admin',
            role='ADMIN',
        )
        teacher_user = User.objects.create_user(
            email='dashboard-teacher@example.com',
            password='TeacherPass!123',
            first_name='Teacher',
            role='TEACHER',
        )
        teacher = teacher_user.teacher
        academic_year = AcademicYear.objects.create(
            name='2026-2027',
            start_date=date(2026, 7, 1),
            end_date=date(2027, 6, 30),
            is_current=True,
        )
        class_obj = Class.objects.create(name='Class 1', order=1)
        subject = Subject.objects.create(name='Mathematics', code='MATH')
        class_subject = ClassSubject.objects.create(
            class_obj=class_obj,
            subject=subject,
            academic_year=academic_year,
        )
        submission = ExamMarkSubmission.objects.create(
            class_subject=class_subject,
            teacher=teacher,
            academic_year=academic_year,
            exam_name='Midterm',
            status=ExamMarkSubmission.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )

        self.client.force_login(admin)
        response = self.client.get(reverse('accounts:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'action="{reverse("exams:approve", args=[submission.pk])}"',
        )
        self.assertContains(response, 'Approve this submission and generate results?')


class RoleDashboardRoutingTests(TestCase):
    def test_student_without_profile_is_repaired_and_routed_to_dashboard(self):
        student_user = User.objects.create_user(
            email='routing-student@example.com',
            password='RoutingPass!123',
            first_name='Student',
            role='STUDENT',
        )
        student_user.student_profile.delete()

        self.client.force_login(student_user)
        response = self.client.get(reverse('accounts:dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Student Dashboard')
        self.assertTrue(Student.objects.filter(user=student_user).exists())

    def test_accountant_and_librarian_redirect_to_their_dashboards(self):
        accountant = User.objects.create_user(
            email='routing-accountant@example.com',
            password='RoutingPass!123',
            first_name='Accountant',
            role='ACCOUNTANT',
        )
        librarian = User.objects.create_user(
            email='routing-librarian@example.com',
            password='RoutingPass!123',
            first_name='Librarian',
            role='LIBRARIAN',
        )

        for user, dashboard_url in (
            (accountant, reverse('fees:accountant_dashboard')),
            (librarian, reverse('library:dashboard')),
        ):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse('accounts:dashboard'))
                self.assertRedirects(
                    response,
                    dashboard_url,
                    fetch_redirect_response=False,
                )

    def test_accountant_and_librarian_dashboard_pages_render(self):
        accountant = User.objects.create_user(
            email='render-accountant@example.com',
            password='RoutingPass!123',
            first_name='Accountant',
            role='ACCOUNTANT',
        )
        librarian = User.objects.create_user(
            email='render-librarian@example.com',
            password='RoutingPass!123',
            first_name='Librarian',
            role='LIBRARIAN',
        )

        for user, dashboard_url, heading in (
            (
                accountant,
                reverse('fees:accountant_dashboard'),
                'Accountant Dashboard',
            ),
            (
                librarian,
                reverse('library:dashboard'),
                'Librarian Dashboard',
            ),
        ):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(dashboard_url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, heading)

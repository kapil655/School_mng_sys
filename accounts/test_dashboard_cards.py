from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import AcademicYear, Class, Section
from accounts.models import User
from exams.models import Result
from notices.models import Notice, SchoolEvent
from students.models import Student
from teachers.models import ExamMarkSubmission, Teacher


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
        for admin_path in (
            'schedule_periods',
            'publish_marks',
            'make_notices',
            'exam_schedule',
            'attendance_overview',
            'school_events',
            'admin_reports',
        ):
            self.assertContains(response, reverse(f'accounts:{admin_path}'))
        self.assertContains(response, reverse('fees:management'))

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

    def test_publish_all_marks_records_publisher(self):
        year = AcademicYear.objects.create(
            name='2027-2028',
            start_date=date(2027, 7, 1),
            end_date=date(2028, 6, 30),
        )
        class_obj = Class.objects.create(name='Class 6', order=6)
        from academics.models import ClassSubject, Subject
        subject = Subject.objects.create(name='Science', code='SCI6')
        mapping = ClassSubject.objects.create(
            class_obj=class_obj,
            subject=subject,
            academic_year=year,
        )
        student_user = User.objects.create_user(
            email='marks-student@example.com',
            password='StudentPass!123',
            first_name='Marks',
            role='STUDENT',
        )
        teacher = User.objects.create_user(
            email='marks-teacher@example.com',
            password='TeacherPass!123',
            first_name='Teacher',
            role='TEACHER',
        ).teacher
        submission = ExamMarkSubmission.objects.create(
            class_subject=mapping,
            teacher=teacher,
            academic_year=year,
            exam_name='Midterm',
            status=ExamMarkSubmission.Status.APPROVED,
        )
        result = Result.objects.create(
            student=student_user,
            submission=submission,
            academic_year=year,
            total_marks=100,
            obtained_marks=83,
            grade='A',
        )

        response = self.client.post(reverse('accounts:publish_marks'), {
            'action': 'publish_all',
            'grade': str(class_obj.pk),
            'exam': str(submission.pk),
        })

        self.assertRedirects(
            response,
            f"{reverse('accounts:publish_marks')}?grade={class_obj.pk}&exam={submission.pk}",
            fetch_redirect_response=False,
        )
        result.refresh_from_db()
        self.assertTrue(result.is_published)
        self.assertEqual(result.published_by, self.admin)
        self.assertIsNotNone(result.published_at)

    def test_notice_create_and_navbar_visibility(self):
        response = self.client.post(reverse('accounts:notice_add'), {
            'title': 'Welcome back',
            'content': 'School opens next week.',
            'audience': 'ALL',
            'target_grade': '',
            'expires_at': '',
            'is_active': 'on',
            'is_pinned': 'on',
        })

        self.assertRedirects(
            response,
            reverse('accounts:make_notices'),
            fetch_redirect_response=False,
        )
        notice = Notice.objects.get(title='Welcome back')
        self.assertEqual(notice.created_by, self.admin)
        self.assertContains(self.client.get(reverse('accounts:dashboard')), 'Welcome back')

    def test_exam_schedule_and_school_event_create(self):
        from academics.models import Grade
        grade = Grade.objects.create(grade_number=7)
        from academics.models import Subject
        subject = Subject.objects.create(name='English', code='ENG7')
        subject.grades.add(grade)
        response = self.client.post(reverse('accounts:exam_schedule_add'), {
            'title': 'Unit assessment',
            'grade': str(grade.pk),
            'subject': str(subject.pk),
            'exam_date': '2027-03-20',
            'start_time': '09:00',
            'duration': '90',
            'max_marks': '100',
        })
        self.assertRedirects(
            response,
            reverse('accounts:exam_schedule'),
            fetch_redirect_response=False,
        )

        response = self.client.post(reverse('accounts:school_event_add'), {
            'title': 'Spring fair',
            'description': 'School community event.',
            'event_date': '2027-04-15',
            'event_type': SchoolEvent.EventType.EVENT,
        })
        self.assertRedirects(
            response,
            reverse('accounts:school_events'),
            fetch_redirect_response=False,
        )
        self.assertTrue(SchoolEvent.objects.filter(title='Spring fair').exists())

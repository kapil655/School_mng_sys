from django.contrib.auth import get_user_model
from django.contrib import admin
from django.test import RequestFactory
from django.test import TestCase
from django.urls import reverse

from .models import Student


class CustomAdminTemplateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(
            email='admin@example.com',
            password='test-password',
            first_name='Admin',
        )

    def test_admin_index_uses_custom_template(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('admin:index'), secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'admin/index.html')

    def test_student_admin_pages_use_custom_templates(self):
        self.client.force_login(self.admin)

        changelist = self.client.get(
            reverse('admin:students_student_changelist'),
            secure=True,
        )
        add_page = self.client.get(
            reverse('admin:students_student_add'),
            secure=True,
        )

        self.assertEqual(changelist.status_code, 200)
        self.assertTemplateUsed(
            changelist,
            'admin/students/student/change_list.html',
        )
        self.assertEqual(add_page.status_code, 200)
        self.assertTemplateUsed(
            add_page,
            'admin/students/student/change_form.html',
        )

    def test_admin_login_uses_custom_template(self):
        response = self.client.get(
            reverse('admin:index'),
            follow=True,
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'admin/login.html')


class StudentAdminDeleteTests(TestCase):
    def setUp(self):
        self.student_admin = admin.site._registry[Student]
        self.request = RequestFactory().get('/')

    def create_student(self, email):
        return get_user_model().objects.create_user(
            email=email,
            password='test-password',
            first_name='Student',
            role='STUDENT',
        )

    def test_delete_model_deactivates_user_and_removes_profile(self):
        student_user = self.create_student('delete-one@example.com')
        student = student_user.student_profile

        self.student_admin.delete_model(self.request, student)

        student_user.refresh_from_db()
        self.assertFalse(student_user.is_active)
        self.assertFalse(Student.objects.filter(pk=student.pk).exists())

    def test_delete_queryset_deactivates_users_and_removes_profiles(self):
        first_user = self.create_student('delete-two@example.com')
        second_user = self.create_student('delete-three@example.com')
        queryset = Student.objects.filter(
            user__in=[first_user, second_user]
        )

        self.student_admin.delete_queryset(self.request, queryset)

        first_user.refresh_from_db()
        second_user.refresh_from_db()
        self.assertFalse(first_user.is_active)
        self.assertFalse(second_user.is_active)
        self.assertFalse(Student.objects.filter(user__in=[first_user, second_user]).exists())

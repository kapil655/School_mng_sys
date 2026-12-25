from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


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

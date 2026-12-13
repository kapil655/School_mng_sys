from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class ReportExportTests(TestCase):
    def test_admin_can_download_fee_report(self):
        admin = User.objects.create_superuser(
            email='admin@example.com',
            password='TestPass123!',
            first_name='Admin',
            role='SUPER_ADMIN',
        )
        self.client.force_login(admin)
        response = self.client.get(reverse('reports:fees_csv'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')

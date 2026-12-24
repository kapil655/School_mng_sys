from datetime import date

from django.test import TestCase

from .models import AcademicYear


class AcademicYearCurrentTests(TestCase):
    def test_get_current_creates_next_year_after_previous_year_ends(self):
        AcademicYear.objects.create(
            name='2025-2026',
            start_date=date(2025, 7, 1),
            end_date=date(2026, 6, 30),
            is_current=True,
        )

        current = AcademicYear.get_current(today=date(2026, 12, 24))

        self.assertEqual(current.name, '2026-2027')
        self.assertEqual(current.start_date, date(2026, 7, 1))
        self.assertEqual(current.end_date, date(2027, 6, 30))
        self.assertTrue(current.is_current)
        self.assertEqual(
            AcademicYear.objects.filter(is_current=True).count(),
            1,
        )

    def test_get_current_selects_year_containing_today(self):
        AcademicYear.objects.create(
            name='2025-2026',
            start_date=date(2025, 7, 1),
            end_date=date(2026, 6, 30),
            is_current=True,
        )
        expected = AcademicYear.objects.create(
            name='2026-2027',
            start_date=date(2026, 7, 1),
            end_date=date(2027, 6, 30),
            is_current=True,
        )

        current = AcademicYear.get_current(today=date(2026, 12, 24))

        self.assertEqual(current, expected)
        self.assertEqual(
            AcademicYear.objects.filter(is_current=True).count(),
            1,
        )

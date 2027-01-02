from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import TestCase

from .models import AcademicYear, Grade, Subject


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


class CurriculumGradeTests(TestCase):
    def test_elective_subject_cannot_be_assigned_to_grades_one_through_eight(self):
        primary_grade = Grade.objects.create(grade_number=8)
        secondary_grade = Grade.objects.create(grade_number=9)
        elective = Subject.objects.create(
            name='Optional Mathematics',
            code='OPT-MATH-TEST',
            is_elective=True,
            is_compulsory=False,
        )

        with self.assertRaises(ValidationError):
            with transaction.atomic():
                elective.grades.add(primary_grade)

        elective.grades.add(secondary_grade)
        self.assertTrue(elective.grades.filter(pk=secondary_grade.pk).exists())

    def test_grade_form_validation_limits_grade_numbers_to_one_through_twelve(self):
        grade = Grade(grade_number=13)

        with self.assertRaises(ValidationError):
            grade.full_clean()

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

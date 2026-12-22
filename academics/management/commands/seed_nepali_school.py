from datetime import date
from django.core.management.base import BaseCommand
from django.db import transaction
from academics.models import AcademicYear, Class, Section, Subject, ClassSubject


# Subject catalogue: code -> (name, is_elective)
SUBJECTS = {
    'NEP01':   ('Nepali', False),
    'ENG01':   ('English', False),
    'MATH01':  ('Mathematics', False),
    'SCI01':   ('Science', False),
    'SOC01':   ('Social Studies', False),
    'HPE01':   ('Health & Physical Education', False),
    'COMP01':  ('Computer Science', False),
    'OMATH01': ('Optional Mathematics', True),
    'ECO01':   ('Economics', True),
}

# Compulsory subjects per class order
COMPULSORY = {
    1:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01'],
    2:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01'],
    3:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01'],
    4:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01'],
    5:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01'],
    6:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01', 'COMP01'],
    7:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01', 'COMP01'],
    8:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01', 'COMP01'],
    9:  ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01', 'COMP01'],
    10: ['NEP01', 'ENG01', 'MATH01', 'SCI01', 'SOC01', 'HPE01', 'COMP01'],
}

# Electives only for classes 9 and 10
ELECTIVES = {
    9:  ['OMATH01', 'ECO01'],
    10: ['OMATH01', 'ECO01'],
}


class Command(BaseCommand):
    help = 'Seed Nepali school: Classes 1-10, sections, subjects, class-subjects.'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Academic year (current)
        year, created = AcademicYear.objects.get_or_create(
            name='2025-2026',
            defaults={
                'start_date': date(2025, 4, 1),
                'end_date': date(2026, 3, 31),
                'is_current': True,
            },
        )
        if not year.is_current:
            year.is_current = True
            year.save()
        self.stdout.write(f"AcademicYear: {year.name} (current={year.is_current})")

        # 2. Subjects
        subject_objs = {}
        for code, (name, is_elective) in SUBJECTS.items():
            subj, _ = Subject.objects.get_or_create(
                code=code,
                defaults={'name': name, 'is_elective': is_elective},
            )
            subject_objs[code] = subj
        self.stdout.write(f"Subjects: {len(subject_objs)}")

        # 3. Classes 1-10 + Section A
        classes = {}
        for i in range(1, 11):
            cls, _ = Class.objects.get_or_create(
                name=f'Class {i}',
                defaults={'order': i, 'code': f'C{i:02d}'},
            )
            classes[i] = cls
            Section.objects.get_or_create(name='A', class_obj=cls)
        self.stdout.write(f"Classes: {len(classes)} (+ Section A each)")

        # 4. ClassSubject links
        cs_count = 0
        for order, cls in classes.items():
            codes = COMPULSORY[order] + ELECTIVES.get(order, [])
            for code in codes:
                subj = subject_objs[code]
                _, was_created = ClassSubject.objects.get_or_create(
                    class_obj=cls,
                    subject=subj,
                    academic_year=year,
                    defaults={
                        'full_marks': 100,
                        'pass_marks': 40,
                        'is_optional': subj.is_elective,
                    },
                )
                if was_created:
                    cs_count += 1
        self.stdout.write(f"ClassSubject rows created: {cs_count}")

        self.stdout.write(self.style.SUCCESS(
            f"Done. Classes={Class.objects.count()}, "
            f"Subjects={Subject.objects.count()}, "
            f"ClassSubjects={ClassSubject.objects.count()}"
        ))  
from django.core.management.base import BaseCommand
from django.db import transaction

from academics.models import Class, Grade, Section, Subject


PRIMARY = [
    ('Nepali', 'NEP'),
    ('English', 'ENG'),
    ('Mathematics', 'MAT'),
    ('Science & Technology', 'SCT'),
    ('Social Studies & Human Value', 'SSH'),
    ('Physical & Health Education', 'PHE'),
    ('Creative Arts / Local Curriculum', 'CAL'),
]

MIDDLE = [
    ('Nepali', 'NEP'),
    ('English', 'ENG'),
    ('Mathematics', 'MAT'),
    ('Science & Technology', 'SCT'),
    ('Social Studies & Human Value', 'SSH'),
    ('Physical & Health Education', 'PHE'),
    ('Computer Science / Creative Arts', 'CCA'),
]

SECONDARY = [
    ('Nepali', 'NEP', True),
    ('English', 'ENG', True),
    ('Mathematics', 'MAT', True),
    ('Science & Technology', 'SCT', True),
    ('Social Studies', 'SOC', True),
    ('Computer Science', 'CSC', False),
    ('Optional Mathematics', 'OPT', False),
    ('Accountancy / Economics', 'AEC', False),
    ('Health, Population & Environment', 'HPE', False),
    ('Agriculture', 'AGR', False),
    ('Technical Stream', 'TEC', False),
    ('Sanskrit / Local Language', 'SLL', False),
]

STREAM_SUBJECTS = {
    'SCIENCE': [
        ('Physics', 'PHY', True),
        ('Chemistry', 'CHE', True),
        ('Biology', 'BIO', False),
        ('Mathematics', 'MAT', False),
        ('Computer Science', 'CSC', False),
    ],
    'MANAGEMENT': [
        ('Accountancy', 'ACC', True),
        ('Economics', 'ECO', True),
        ('Business Studies', 'BUS', True),
        ('Hotel Management', 'HMT', False),
        ('Computer Science', 'CSC', False),
    ],
    'HUMANITIES': [
        ('Sociology', 'SOC', True),
        ('Psychology', 'PSY', True),
        ('Mass Communication', 'MCO', False),
        ('Rural Development', 'RUD', False),
    ],
    'LAW': [
        ('Legal Studies', 'LEG', True),
        ('Jurisprudence', 'JUR', True),
        ('Constitutional Law', 'CON', False),
        ('Economics', 'ECO', False),
    ],
}


class Command(BaseCommand):
    help = 'Seed Grade 1–12 Nepal curriculum subjects and link existing classes.'

    @transaction.atomic
    def handle(self, *args, **options):
        Grade.objects.bulk_create(
            [Grade(grade_number=number) for number in range(1, 13)],
            ignore_conflicts=True,
        )
        grades = {
            grade.grade_number: grade
            for grade in Grade.objects.filter(grade_number__range=(1, 12))
        }
        definitions_by_code = {}
        for number in range(1, 13):
            if number <= 5:
                definitions = [
                    (name, code, True, None)
                    for name, code in PRIMARY
                ]
            elif number <= 8:
                definitions = [
                    (name, code, True, None)
                    for name, code in MIDDLE
                ]
            elif number <= 10:
                definitions = [
                    (name, code, compulsory, None)
                    for name, code, compulsory in SECONDARY
                ]
            else:
                definitions = [
                    ('Nepali', 'NEP', True, None),
                    ('English', 'ENG', True, None),
                ]
                for stream, stream_subjects in STREAM_SUBJECTS.items():
                    definitions.extend(
                        (name, code, compulsory, stream)
                        for name, code, compulsory in stream_subjects
                    )

            for name, code, compulsory, stream in definitions:
                if number <= 8 and not compulsory:
                    raise ValueError('Elective curriculum subjects cannot be seeded below Grade 9.')
                stream_code = f'{stream[:3]}-' if stream else ''
                subject_code = f'G{number}{stream_code}{code}'
                definitions_by_code[subject_code] = (
                    number, name, compulsory, stream
                )

        existing = {
            subject.code: subject
            for subject in Subject.objects.filter(
                code__in=definitions_by_code
            )
        }
        to_create = []
        to_update = []
        for code, (number, name, compulsory, stream) in definitions_by_code.items():
            values = {
                'name': name,
                'is_compulsory': compulsory,
                'is_elective': not compulsory,
                'stream': stream,
            }
            if code in existing:
                subject = existing[code]
                for field, value in values.items():
                    setattr(subject, field, value)
                to_update.append(subject)
            else:
                to_create.append(Subject(code=code, **values))

        Subject.objects.bulk_create(to_create, batch_size=500)
        Subject.objects.bulk_update(
            to_update,
            ['name', 'is_compulsory', 'is_elective', 'stream'],
            batch_size=500,
        )
        subjects = {
            subject.code: subject
            for subject in Subject.objects.filter(code__in=definitions_by_code)
        }

        section_pairs = []
        for grade_number, section_id in Section.objects.filter(
            class_obj__order__range=(1, 12)
        ).values_list('class_obj__order', 'pk'):
            section_pairs.append((grades[grade_number].pk, section_id))
        sections_through = Grade.sections.through
        existing_section_pairs = set(
            sections_through.objects.values_list('grade_id', 'section_id')
        )
        sections_through.objects.bulk_create(
            [
                sections_through(grade_id=grade_id, section_id=section_id)
                for grade_id, section_id in section_pairs
                if (grade_id, section_id) not in existing_section_pairs
            ],
            ignore_conflicts=True,
            batch_size=500,
        )

        subject_pairs = [
            (subjects[code].pk, grades[number].pk)
            for code, (number, _name, _compulsory, _stream)
            in definitions_by_code.items()
        ]
        subject_through = Subject.grades.through
        existing_subject_pairs = set(
            subject_through.objects.filter(
                subject_id__in=[subject_id for subject_id, _ in subject_pairs]
            ).values_list('subject_id', 'grade_id')
        )
        missing_subject_pairs = [
            (subject_id, grade_id)
            for subject_id, grade_id in subject_pairs
            if (subject_id, grade_id) not in existing_subject_pairs
        ]
        subject_through.objects.bulk_create(
            [
                subject_through(subject_id=subject_id, grade_id=grade_id)
                for subject_id, grade_id in missing_subject_pairs
            ],
            ignore_conflicts=True,
            batch_size=500,
        )

        self.stdout.write(self.style.SUCCESS(
            f'Seeded Grade 1–12 curriculum: {len(to_create)} subjects created, '
            f'{len(missing_subject_pairs)} grade links added.'
        ))

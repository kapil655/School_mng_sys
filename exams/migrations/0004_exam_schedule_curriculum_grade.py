import django.db.models.deletion
from django.db import migrations, models


def map_exam_schedule_grades(apps, schema_editor):
    ExamSchedule = apps.get_model('exams', 'ExamSchedule')
    Grade = apps.get_model('academics', 'Grade')
    database = schema_editor.connection.alias

    schedules = ExamSchedule.objects.using(database).select_related('grade')
    for schedule in schedules.iterator():
        number = schedule.grade.order
        if not 1 <= number <= 12:
            raise RuntimeError(
                f'Cannot map exam schedule {schedule.pk}: its class order '
                f'{number} is outside the supported Grade 1–12 range.'
            )
        grade, _ = Grade.objects.using(database).get_or_create(
            grade_number=number,
        )
        ExamSchedule.objects.using(database).filter(pk=schedule.pk).update(
            grade_curriculum_id=grade.pk,
        )


class Migration(migrations.Migration):

    dependencies = [
        ('academics', '0003_subject_is_compulsory_subject_stream_grade_and_more'),
        ('exams', '0003_marks'),
    ]

    operations = [
        migrations.AddField(
            model_name='examschedule',
            name='grade_curriculum',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='exam_schedules',
                to='academics.grade',
            ),
        ),
        migrations.RunPython(
            map_exam_schedule_grades,
            migrations.RunPython.noop,
        ),
        migrations.RemoveField(
            model_name='examschedule',
            name='grade',
        ),
        migrations.RenameField(
            model_name='examschedule',
            old_name='grade_curriculum',
            new_name='grade',
        ),
        migrations.AlterField(
            model_name='examschedule',
            name='grade',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='exam_schedules',
                to='academics.grade',
            ),
        ),
        migrations.AlterModelOptions(
            name='examschedule',
            options={
                'ordering': [
                    'exam_date',
                    'start_time',
                    'grade__grade_number',
                    'subject__name',
                ],
            },
        ),
    ]

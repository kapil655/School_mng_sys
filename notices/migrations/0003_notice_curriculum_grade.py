import django.db.models.deletion
from django.db import migrations, models


def map_notice_grades(apps, schema_editor):
    Notice = apps.get_model('notices', 'Notice')
    Grade = apps.get_model('academics', 'Grade')
    database = schema_editor.connection.alias

    notices = Notice.objects.using(database).filter(
        target_grade__isnull=False,
    ).select_related('target_grade')
    for notice in notices.iterator():
        number = notice.target_grade.order
        if not 1 <= number <= 12:
            raise RuntimeError(
                f'Cannot map notice {notice.pk}: its class order {number} '
                f'is outside the supported Grade 1–12 range.'
            )
        grade, _ = Grade.objects.using(database).get_or_create(
            grade_number=number,
        )
        Notice.objects.using(database).filter(pk=notice.pk).update(
            target_grade_curriculum_id=grade.pk,
        )


class Migration(migrations.Migration):

    dependencies = [
        ('academics', '0003_subject_is_compulsory_subject_stream_grade_and_more'),
        ('notices', '0002_schoolevent_notice_created_by_notice_expires_at_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='notice',
            name='target_grade_curriculum',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='notices',
                to='academics.grade',
            ),
        ),
        migrations.RunPython(map_notice_grades, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='notice',
            name='target_grade',
        ),
        migrations.RenameField(
            model_name='notice',
            old_name='target_grade_curriculum',
            new_name='target_grade',
        ),
        migrations.AlterField(
            model_name='notice',
            name='target_grade',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='notices',
                to='academics.grade',
            ),
        ),
    ]

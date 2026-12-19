from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import User, Profile


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
        _ensure_role_profile(instance)


def _ensure_role_profile(user):
    try:
        if user.role == 'TEACHER':
            from teachers.models import Teacher
            from academics.models import ClassSubject

            teacher, _ = Teacher.objects.get_or_create(
                user=user,
                defaults={'employee_id': f'T{user.id:04d}'},
            )

            # Assign the chosen subject
            selected_subject_cs = getattr(user, '_teacher_subject', None)
            selected_class = getattr(user, '_teacher_class', None)

            if selected_subject_cs:
                teacher.assigned_classes.add(selected_subject_cs)
            elif selected_class:
                cs_list = ClassSubject.objects.filter(class_obj=selected_class)
                teacher.assigned_classes.set(cs_list)

        elif user.role == 'STUDENT':
            from students.models import Student
            from academics.models import Section, AcademicYear, ClassSubject

            student, _ = Student.objects.get_or_create(
                user=user,
                defaults={'roll_number': f'C{user.id}R1'},
            )

            selected_class = getattr(user, '_selected_class', None)
            selected_elective = getattr(user, '_selected_elective', None)
            current_year = AcademicYear.objects.filter(is_current=True).first()

            if selected_class and current_year:
                default_section = Section.objects.filter(class_obj=selected_class).first()
                if default_section:
                    student.section = default_section
                    student.academic_year = current_year
                    student.save()
                if selected_elective:
                    ClassSubject.objects.get_or_create(
                        class_obj=selected_class, subject=selected_elective,
                        academic_year=current_year,
                        defaults={'full_marks': 100, 'pass_marks': 40}
                    )

            from fees.models import FeeStructure, Invoice
            if student.section:
                fs = FeeStructure.objects.filter(
                    class_obj=student.section.class_obj,
                    academic_year=student.academic_year).first()
                if fs:
                    Invoice.objects.get_or_create(
                        student=user, fee_structure=fs,
                        defaults={'amount_due': fs.amount})

        elif user.role == 'PARENT':
            from .models import Profile
            profile, _ = Profile.objects.get_or_create(user=user)
            selected_child = getattr(user, '_selected_child', None)
            if selected_child:
                profile.child = selected_child
                profile.save()

    except Exception:
        pass
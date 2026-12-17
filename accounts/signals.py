from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import User, Profile


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        profile = Profile.objects.get_or_create(user=instance)[0]
        _ensure_role_profile(instance, profile)
    else:
        # If role changed later, ensure profile updates
        profile = Profile.objects.get_or_create(user=instance)[0]
        _ensure_role_profile(instance, profile)


def _ensure_role_profile(user, profile):
    try:
        if user.role == 'TEACHER':
            from teachers.models import Teacher
            Teacher.objects.get_or_create(user=user)

        elif user.role == 'STUDENT':
            from students.models import Student
            from academics.models import Section, AcademicYear

            student, created = Student.objects.get_or_create(user=user)

            if created or not student.section:
                selected_class = getattr(user, '_selected_class', None)
                if selected_class:
                    default_section = Section.objects.filter(class_obj=selected_class).first()
                else:
                    default_section = Section.objects.first()

                current_year = AcademicYear.objects.filter(is_current=True).first()
                if default_section and current_year:
                    student.section = default_section
                    student.academic_year = current_year
                    student.save()

            # Register elective
            selected_elective = getattr(user, '_selected_elective', None)
            if selected_elective and student.section:
                from academics.models import ClassSubject
                ClassSubject.objects.get_or_create(
                    class_obj=student.section.class_obj,
                    subject=selected_elective,
                    academic_year=student.academic_year,
                    defaults={'full_marks': 100, 'pass_marks': 40}
                )

            # Auto-create Fee Invoice
            from fees.models import FeeStructure, Invoice
            if student.section:
                fee_structure = FeeStructure.objects.filter(
                    class_obj=student.section.class_obj,
                    academic_year=student.academic_year
                ).first()
                if fee_structure:
                    Invoice.objects.get_or_create(
                        student=user, fee_structure=fee_structure,
                        defaults={'amount_due': fee_structure.amount}
                    )

        # 🚨 NEW: PARENT — link to child
        elif user.role == 'PARENT':
            selected_child = getattr(user, '_selected_child', None)
            if selected_child:
                profile.child = selected_child
                profile.save()
                
    except Exception as e:
        pass
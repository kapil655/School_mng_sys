from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import User, Profile


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
        _ensure_role_profile(instance)


def _ensure_role_profile(user):
    """Auto-create Teacher/Student rows AND assign a section + fee invoice."""
    try:
        if user.role == 'TEACHER':
            from teachers.models import Teacher
            Teacher.objects.get_or_create(
                user=user,
                defaults={'employee_id': f'T{user.id:04d}'},
            )

        elif user.role == 'STUDENT':
            from students.models import Student
            from academics.models import Section, AcademicYear
            
            student, created = Student.objects.get_or_create(
                user=user,
                defaults={'roll_number': f'R{user.id:04d}'},
            )
            
            # Auto-assign the first section + current academic year
            if created or not student.section:
                default_section = Section.objects.first()
                current_year = AcademicYear.objects.filter(is_current=True).first()
                if default_section and current_year:
                    student.section = default_section
                    student.academic_year = current_year
                    student.save()
            
            # Auto-generate an initial Fee invoice
            from fees.models import FeeStructure, Invoice
            if student.section:
                fee_structure = FeeStructure.objects.filter(
                    class_obj=student.section.class_obj,
                    academic_year=student.academic_year
                ).first()
                
                if fee_structure:
                    Invoice.objects.get_or_create(
                        student=user,
                        fee_structure=fee_structure,
                        defaults={'amount_due': fee_structure.amount}
                    )
                    
    except Exception:
        # Fails silently on first run before all tables exist
        pass
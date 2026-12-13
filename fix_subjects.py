import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from academics.models import Subject, Class, ClassSubject, AcademicYear
from students.models import Student

print("Fixing database...")

# 1. Get current year and Class 1
year = AcademicYear.objects.filter(is_current=True).first()
cls1 = Class.objects.filter(name__iexact="Class 1").first()

if not year or not cls1:
    print("❌ Error: Missing Academic Year or Class 1.")
else:
    print(f"Found: {cls1.name} | Year: {year.name}")

    # 2. Define the 7 core subjects for Class 1
    subject_data = [
        ('NEP01', 'Nepali'),
        ('ENG01', 'English'),
        ('GRAM01', 'Grammar'),
        ('MATH01', 'Mathematics'),
        ('SCI01', 'Science'),
        ('SOC01', 'Social Studies'),
        ('CS01', 'Computer Science')
    ]

    # 3. Create them and map them
    for code, name in subject_data:
        # Create subject if it doesn't exist
        subj, _ = Subject.objects.get_or_create(code=code, defaults={'name': name})
        
        # Map to Class 1
        obj, created = ClassSubject.objects.update_or_create(
            class_obj=cls1, 
            subject=subj, 
            academic_year=year,
            defaults={'full_marks': 100, 'pass_marks': 40}
        )
        
        if created:
            print(f"✅ Mapped new subject: {name}")
        else:
            print(f"🔁 Subject already mapped: {name}")

    # 4. Verify
    total = ClassSubject.objects.filter(class_obj=cls1, academic_year=year).count()
    print(f"\n🎉 SUCCESS! Class 1 now has {total} subjects in the database.")

    # 5. Verify Student
    s = Student.objects.filter(user__email__startswith='student').first()
    if s:
        print(f"\nStudent Check: {s.user.email}")
        print(f"Class: {s.section.class_obj.name}")
        print(f"Year: {s.academic_year.name}")
        
        subs = ClassSubject.objects.filter(class_obj=s.section.class_obj, academic_year=s.academic_year)
        print(f"Subjects this student should see: {subs.count()}")
        for sub in subs:
            print(f" - {sub.subject.name}")
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from library.models import Book

print("🚀 Starting book update...")

count = 0
for b in Book.objects.all():
    # Check if "Class " is in the title (e.g., "Mero Nepali Class 1")
    if "Class " in b.title:
        try:
            # Extract the number after "Class "
            # "Mero Nepali Class 1" -> splits to "1" -> converts to int 1 -> converts to string "1"
            extracted_class = b.title.split("Class ")[1].split()[0]
            b.book_class = str(extracted_class)
            b.save()
            count += 1
        except Exception as e:
            pass

print(f"✅ SUCCESS! Updated {count} books to their correct classes.")
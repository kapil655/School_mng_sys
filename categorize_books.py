import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from library.models import Book

print("🚀 Categorizing books...")

# Dictionaries to map keywords to categories
biography_keywords = ["steve", "jobs", "educated", "malala", "mandela", "frank", "anne", "long walk"]
fiction_keywords = ["harry", "potter", "alchemist", "kite", "1984", "animal farm", "gatsby", "mock", "palpasa", "shirish", "muna"]
science_keywords = ["physics", "hawking", "cosmos", "sapiens", "homo", "gene", "dna", "brief history", "astrophysics"]
history_keywords = ["silk", "guns", "art of war", "prince", "history", "society"]

updated_count = 0

for book in Book.objects.all():
    title_lower = book.title.lower()
    
    if any(k in title_lower for k in biography_keywords):
        book.category = 'BIOGRAPHY'
    elif any(k in title_lower for k in fiction_keywords):
        book.category = 'FICTION'
    elif any(k in title_lower for k in science_keywords):
        book.category = 'SCIENCE'
    elif any(k in title_lower for k in history_keywords):
        book.category = 'HISTORY'
    elif "class" in title_lower or "nepali" in title_lower or "english" in title_lower or "math" in title_lower:
        book.category = 'ACADEMIC'
    else:
        book.category = 'OTHER'
        
    book.save()
    updated_count += 1

print(f"✅ Successfully categorized {updated_count} books!")
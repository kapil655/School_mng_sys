import os
import hashlib
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from library.models import Book


def seed_library():
    print("=" * 70)
    print("📚 SEEDING LIBRARY BOOKS (Textbooks + Extra Knowledge)")
    print("=" * 70)

    # ============================================================
    # 1. TEXTBOOKS per class (Class 1–10)
    # ============================================================
    textbooks = [
        # Class 1
        ("Mero Nepali Class 1",          "CDC Nepal", "1",  "ACADEMIC"),
        ("English Reader Class 1",        "CDC Nepal", "1",  "ACADEMIC"),
        ("Hamro Ganit Class 1",           "CDC Nepal", "1",  "ACADEMIC"),
        ("Science & Environment Class 1", "CDC Nepal", "1",  "ACADEMIC"),
        ("Hamro Serophero Class 1",       "CDC Nepal", "1",  "ACADEMIC"),
        ("Computer Science Class 1",      "CDC Nepal", "1",  "ACADEMIC"),

        # Class 2
        ("Mero Nepali Class 2",          "CDC Nepal", "2",  "ACADEMIC"),
        ("English Reader Class 2",        "CDC Nepal", "2",  "ACADEMIC"),
        ("Hamro Ganit Class 2",           "CDC Nepal", "2",  "ACADEMIC"),
        ("Science & Environment Class 2", "CDC Nepal", "2",  "ACADEMIC"),
        ("Hamro Serophero Class 2",       "CDC Nepal", "2",  "ACADEMIC"),
        ("Computer Science Class 2",      "CDC Nepal", "2",  "ACADEMIC"),

        # Class 3
        ("Mero Nepali Class 3",          "CDC Nepal", "3",  "ACADEMIC"),
        ("English Reader Class 3",        "CDC Nepal", "3",  "ACADEMIC"),
        ("Hamro Ganit Class 3",           "CDC Nepal", "3",  "ACADEMIC"),
        ("Science & Environment Class 3", "CDC Nepal", "3",  "ACADEMIC"),
        ("Hamro Serophero Class 3",       "CDC Nepal", "3",  "ACADEMIC"),
        ("Computer Science Class 3",      "CDC Nepal", "3",  "ACADEMIC"),

        # Class 4
        ("Mero Nepali Class 4",          "CDC Nepal", "4",  "ACADEMIC"),
        ("English Reader Class 4",        "CDC Nepal", "4",  "ACADEMIC"),
        ("Hamro Ganit Class 4",           "CDC Nepal", "4",  "ACADEMIC"),
        ("Science & Environment Class 4", "CDC Nepal", "4",  "ACADEMIC"),
        ("Hamro Serophero Class 4",       "CDC Nepal", "4",  "ACADEMIC"),
        ("Computer Science Class 4",      "CDC Nepal", "4",  "ACADEMIC"),

        # Class 5
        ("Mero Nepali Class 5",          "CDC Nepal", "5",  "ACADEMIC"),
        ("English Reader Class 5",        "CDC Nepal", "5",  "ACADEMIC"),
        ("Hamro Ganit Class 5",           "CDC Nepal", "5",  "ACADEMIC"),
        ("Science & Environment Class 5", "CDC Nepal", "5",  "ACADEMIC"),
        ("Hamro Serophero Class 5",       "CDC Nepal", "5",  "ACADEMIC"),
        ("Computer Science Class 5",      "CDC Nepal", "5",  "ACADEMIC"),

        # Class 6
        ("Mero Nepali Class 6",          "CDC Nepal", "6",  "ACADEMIC"),
        ("English Reader Class 6",        "CDC Nepal", "6",  "ACADEMIC"),
        ("Hamro Ganit Class 6",           "CDC Nepal", "6",  "ACADEMIC"),
        ("Science & Technology Class 6",  "CDC Nepal", "6",  "ACADEMIC"),
        ("Social Studies Class 6",        "CDC Nepal", "6",  "ACADEMIC"),
        ("Computer Science Class 6",      "CDC Nepal", "6",  "ACADEMIC"),
        ("Moral Education Class 6",       "CDC Nepal", "6",  "ACADEMIC"),
        ("Occupation & Technology Class 6","CDC Nepal", "6",  "ACADEMIC"),

        # Class 7
        ("Mero Nepali Class 7",          "CDC Nepal", "7",  "ACADEMIC"),
        ("English Reader Class 7",        "CDC Nepal", "7",  "ACADEMIC"),
        ("Hamro Ganit Class 7",           "CDC Nepal", "7",  "ACADEMIC"),
        ("Science & Technology Class 7",  "CDC Nepal", "7",  "ACADEMIC"),
        ("Social Studies Class 7",        "CDC Nepal", "7",  "ACADEMIC"),
        ("Computer Science Class 7",      "CDC Nepal", "7",  "ACADEMIC"),
        ("Moral Education Class 7",       "CDC Nepal", "7",  "ACADEMIC"),
        ("Occupation & Technology Class 7","CDC Nepal", "7",  "ACADEMIC"),

        # Class 8
        ("Mero Nepali Class 8",          "CDC Nepal", "8",  "ACADEMIC"),
        ("English Reader Class 8",        "CDC Nepal", "8",  "ACADEMIC"),
        ("Hamro Ganit Class 8",           "CDC Nepal", "8",  "ACADEMIC"),
        ("Science & Technology Class 8",  "CDC Nepal", "8",  "ACADEMIC"),
        ("Social Studies Class 8",        "CDC Nepal", "8",  "ACADEMIC"),
        ("Computer Science Class 8",      "CDC Nepal", "8",  "ACADEMIC"),
        ("Moral Education Class 8",       "CDC Nepal", "8",  "ACADEMIC"),
        ("Occupation & Technology Class 8","CDC Nepal", "8",  "ACADEMIC"),

        # Class 9
        ("Nepali Class 9",                "CDC Nepal", "9",  "ACADEMIC"),
        ("English Class 9",               "CDC Nepal", "9",  "ACADEMIC"),
        ("Mathematics Class 9",           "CDC Nepal", "9",  "ACADEMIC"),
        ("Science Class 9",               "CDC Nepal", "9",  "ACADEMIC"),
        ("Social Studies Class 9",        "CDC Nepal", "9",  "ACADEMIC"),
        ("Health & Population Class 9",   "CDC Nepal", "9",  "ACADEMIC"),
        ("Optional Mathematics Class 9",  "CDC Nepal", "9",  "ACADEMIC"),
        ("Economics Class 9",             "CDC Nepal", "9",  "ACADEMIC"),

        # Class 10
        ("Nepali Class 10",               "CDC Nepal", "10", "ACADEMIC"),
        ("English Class 10",              "CDC Nepal", "10", "ACADEMIC"),
        ("Mathematics Class 10",          "CDC Nepal", "10", "ACADEMIC"),
        ("Science Class 10",              "CDC Nepal", "10", "ACADEMIC"),
        ("Social Studies Class 10",       "CDC Nepal", "10", "ACADEMIC"),
        ("Health & Population Class 10",  "CDC Nepal", "10", "ACADEMIC"),
        ("Optional Mathematics Class 10", "CDC Nepal", "10", "ACADEMIC"),
        ("Economics Class 10",            "CDC Nepal", "10", "ACADEMIC"),
    ]

    # ============================================================
    # 2. EXTRA-KNOWLEDGE books (visible to ALL classes)
    # ============================================================
    extra_books = [
        # Biography
        ("Steve Jobs",                          "Walter Isaacson",   "ALL", "BIOGRAPHY"),
        ("Long Walk to Freedom",                "Nelson Mandela",    "ALL", "BIOGRAPHY"),
        ("The Diary of a Young Girl",           "Anne Frank",        "ALL", "BIOGRAPHY"),
        ("Educated",                            "Tara Westover",     "ALL", "BIOGRAPHY"),
        ("I Am Malala",                         "Malala Yousafzai",  "ALL", "BIOGRAPHY"),

        # Fiction
        ("The Alchemist",                       "Paulo Coelho",      "ALL", "FICTION"),
        ("The Kite Runner",                     "Khaled Hosseini",   "ALL", "FICTION"),
        ("1984",                                "George Orwell",     "ALL", "FICTION"),
        ("Animal Farm",                         "George Orwell",     "ALL", "FICTION"),
        ("The Great Gatsby",                    "F. Scott Fitzgerald","ALL","FICTION"),
        ("Palpasa Cafe",                        "Narayan Wagle",     "ALL", "FICTION"),
        ("Shirish Ko Phool",                    "Parijat",           "ALL", "FICTION"),
        ("Muna Madan",                          "Laxmi Prasad Devkota","ALL","FICTION"),
        ("Harry Potter and the Philosopher's Stone","J.K. Rowling",  "ALL", "FICTION"),

        # Science & Technology
        ("A Brief History of Time",             "Stephen Hawking",   "ALL", "SCIENCE"),
        ("Cosmos",                              "Carl Sagan",        "ALL", "SCIENCE"),
        ("Sapiens: A Brief History of Humankind","Yuval Noah Harari","ALL","SCIENCE"),
        ("Homo Deus",                           "Yuval Noah Harari", "ALL", "SCIENCE"),
        ("The Selfish Gene",                    "Richard Dawkins",   "ALL", "SCIENCE"),
        ("Clean Code",                          "Robert C. Martin",  "ALL", "SCIENCE"),
        ("The Pragmatic Programmer",            "Andrew Hunt",       "ALL", "SCIENCE"),
        ("Astrophysics for People in a Hurry",  "Neil deGrasse Tyson","ALL","SCIENCE"),

        # History & Society
        ("Guns, Germs, and Steel",              "Jared Diamond",     "ALL", "HISTORY"),
        ("The Silk Roads",                      "Peter Frankopan",   "ALL", "HISTORY"),
        ("21 Lessons for the 21st Century",     "Yuval Noah Harari", "ALL", "HISTORY"),
        ("Man's Search for Meaning",            "Viktor E. Frankl",  "ALL", "HISTORY"),
        ("The Art of War",                      "Sun Tzu",           "ALL", "HISTORY"),

        # Other (Self-development, business, GK)
        ("Atomic Habits",                       "James Clear",       "ALL", "OTHER"),
        ("Deep Work",                           "Cal Newport",       "ALL", "OTHER"),
        ("Thinking, Fast and Slow",             "Daniel Kahneman",   "ALL", "OTHER"),
        ("Rich Dad Poor Dad",                   "Robert T. Kiyosaki","ALL", "OTHER"),
        ("How to Win Friends and Influence People","Dale Carnegie",  "ALL", "OTHER"),
        ("The 7 Habits of Highly Effective People","Stephen R. Covey","ALL", "OTHER"),
        ("Outliers",                            "Malcolm Gladwell",  "ALL", "OTHER"),
        ("Ikigai",                              "Héctor García",     "ALL", "OTHER"),
        ("The Psychology of Money",             "Morgan Housel",     "ALL", "OTHER"),
        ("General Knowledge Book",              "Pearson",           "ALL", "OTHER"),
    ]

    all_books = textbooks + extra_books

    print(f"\n📖 Total books to seed: {len(all_books)}")
    print(f"   Textbooks    : {len(textbooks)}")
    print(f"   Extra-knowledge: {len(extra_books)}\n")

    created_count = 0
    skipped_count = 0

    for title, author, book_class, category in all_books:
        # Unique check by title
        if Book.objects.filter(title__iexact=title).exists():
            skipped_count += 1
            continue

        isbn = f"ISBN-{hashlib.sha256(title.encode()).hexdigest()[:12]}"
        Book.objects.create(
            title=title,
            author=author,
            book_class=book_class,
            category=category,
            total_copies=5,
            isbn=isbn,
        )
        created_count += 1

    print(f"✅ Created: {created_count}")
    print(f"🔁 Skipped (already exist): {skipped_count}")

    # ---- Final summary ----
    print("\n" + "=" * 70)
    print("📊 LIBRARY SUMMARY")
    print("=" * 70)
    print(f"Total Books       : {Book.objects.count()}")
    print()

    # Per category
    print("📋 By Category:")
    for cat_val, cat_label in Book.CATEGORY_CHOICES:
        c = Book.objects.filter(category=cat_val).count()
        if c:
            print(f"  {cat_label:25} : {c}")

    print("\n📋 By Class:")
    for cls_val, cls_label in Book.CLASS_CHOICES:
        c = Book.objects.filter(book_class=cls_val).count()
        if c:
            print(f"  {cls_label:15} : {c}")


if __name__ == '__main__':
    seed_library()
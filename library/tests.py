from django.test import TestCase
from django.urls import reverse

from academics.models import Class, Section
from accounts.models import User
from .models import Book


class GradeTenLibraryVisibilityTests(TestCase):
    def setUp(self):
        class_ten = Class.objects.create(name='Class 10', order=10)
        section = Section.objects.create(name='A', class_obj=class_ten)
        self.student = User.objects.create_user(
            email='grade10@example.com',
            password='test-password',
            first_name='Grade',
            last_name='Ten',
            role='STUDENT',
        )
        self.student.student_profile.section = section
        self.student.student_profile.save(update_fields=['section'])

        self.class_ten_academic = Book.objects.create(
            title='Class 10 Mathematics',
            author='Author',
            isbn='10-MATH',
            book_class='10',
            category='ACADEMIC',
        )
        self.class_ten_extra = Book.objects.create(
            title='Class 10 Extra Story',
            author='Author',
            isbn='10-EXTRA',
            book_class='10',
            category='OTHER',
        )
        self.class_nine_academic = Book.objects.create(
            title='Class 9 Mathematics',
            author='Author',
            isbn='9-MATH',
            book_class='9',
            category='ACADEMIC',
        )
        self.class_nine_extra = Book.objects.create(
            title='Class 9 Extra Story',
            author='Author',
            isbn='9-EXTRA',
            book_class='9',
            category='OTHER',
        )
        self.class_ten_fiction = Book.objects.create(
            title='Class 10 Fiction',
            author='Author',
            isbn='10-FICTION',
            book_class='10',
            category='FICTION',
        )

    def _get_books(self, query=''):
        self.client.force_login(self.student)
        response = self.client.get(
            f"{reverse('library:book_list')}{query}",
            secure=True,
            HTTP_HOST='localhost',
        )
        self.assertEqual(response.status_code, 200)
        return response, list(response.context['books'])

    def test_grade_ten_student_sees_only_own_academic_and_extra_books(self):
        _, books = self._get_books()

        self.assertEqual(
            {book.pk for book in books},
            {
                self.class_ten_academic.pk,
                self.class_ten_extra.pk,
                self.class_nine_extra.pk,
            },
        )

    def test_grade_ten_student_cannot_override_class_with_query_parameter(self):
        _, books = self._get_books('?class=9')

        self.assertNotIn(self.class_nine_academic, books)
        self.assertIn(self.class_ten_academic, books)

    def test_search_bar_filters_the_student_visible_books(self):
        _, books = self._get_books('?q=Extra')

        self.assertEqual(
            {book.pk for book in books},
            {self.class_ten_extra.pk, self.class_nine_extra.pk},
        )

    def test_search_results_can_be_sorted_by_title(self):
        _, books = self._get_books('?q=Extra&sort=title_desc')

        self.assertEqual(
            [book.title for book in books],
            ['Class 9 Extra Story', 'Class 10 Extra Story'],
        )

    def test_invalid_sort_falls_back_to_title(self):
        _, books = self._get_books('?q=Extra&sort=unknown')

        self.assertEqual(
            [book.title for book in books],
            ['Class 10 Extra Story', 'Class 9 Extra Story'],
        )

    def test_librarian_can_open_add_book_page(self):
        librarian = User.objects.create_user(
            email='librarian@example.com',
            password='test-password',
            first_name='Library',
            role='LIBRARIAN',
        )
        self.client.force_login(librarian)

        response = self.client.get(
            reverse('library:book_add'),
            secure=True,
            HTTP_HOST='localhost',
        )

        self.assertEqual(response.status_code, 200)

    def test_librarian_category_filter_and_add_book_initial_category(self):
        librarian = User.objects.create_user(
            email='category-librarian@example.com',
            password='test-password',
            first_name='Category',
            role='LIBRARIAN',
        )
        self.client.force_login(librarian)

        response = self.client.get(
            f"{reverse('library:book_list')}?category=OTHER",
            secure=True,
            HTTP_HOST='localhost',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {book.pk for book in response.context['books']},
            {self.class_ten_extra.pk, self.class_nine_extra.pk},
        )
        self.assertEqual(
            [value for value, _ in response.context['category_choices']],
            [
                'ACADEMIC',
                'BIOGRAPHY',
                'FICTION',
                'SCIENCE',
                'HISTORY',
                'OTHER',
            ],
        )

        response = self.client.get(
            f"{reverse('library:book_add')}?category=OTHER",
            secure=True,
            HTTP_HOST='localhost',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['form'].initial['category'], 'OTHER')

    def test_librarian_can_add_a_book(self):
        librarian = User.objects.create_user(
            email='add-book-librarian@example.com',
            password='test-password',
            first_name='Add',
            role='LIBRARIAN',
        )
        self.client.force_login(librarian)

        response = self.client.post(
            reverse('library:book_add'),
            {
                'title': 'Browser Added Book',
                'author': 'Test Author',
                'isbn': 'BROWSER-ADDED',
                'total_copies': 3,
                'book_class': '10',
                'category': 'OTHER',
            },
            secure=True,
            HTTP_HOST='localhost',
        )

        self.assertRedirects(
            response,
            reverse('library:book_list'),
            fetch_redirect_response=False,
        )
        self.assertTrue(
            Book.objects.filter(
                title='Browser Added Book',
                book_class='10',
                category='OTHER',
            ).exists()
        )

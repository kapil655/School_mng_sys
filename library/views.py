from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, CreateView, UpdateView, View
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
import re
from .models import Book, BookIssue
from .forms import BookForm, BorrowBookForm, ReturnBookForm


SORT_OPTIONS = {
    'title': ('title', 'Title (A-Z)'),
    'title_desc': ('-title', 'Title (Z-A)'),
    'author': ('author', 'Author (A-Z)'),
    'class': ('book_class', 'Class (Low-High)'),
    'category': ('category', 'Category (A-Z)'),
}


def _is_library_staff(user):
    return user.is_superuser or user.role in (
        'ADMIN', 'SUPER_ADMIN', 'LIBRARIAN'
    )


def _student_class_number(user):
    profile = getattr(user, 'student_profile', None)
    section = getattr(profile, 'section', None)
    class_obj = getattr(section, 'class_obj', None)
    if not class_obj:
        return None

    match = re.search(r'\d+', class_obj.name)
    return match.group(0) if match else None


class AdminLibrarianMixin(UserPassesTestMixin):
    def test_func(self):
        return _is_library_staff(self.request.user)

    def handle_no_permission(self):
        return redirect('accounts:dashboard')


# ==========================================
# COMBINED BOOK LIST (Admin + Student + Teacher)
# ==========================================
class BookListView(LoginRequiredMixin, ListView):
    model = Book
    template_name = 'library/book_list.html'
    context_object_name = 'books'

    def _apply_sort(self, queryset):
        sort = self.request.GET.get('sort', 'title')
        field = SORT_OPTIONS.get(sort, SORT_OPTIONS['title'])[0]
        return queryset.order_by(field, 'pk')

    def get_queryset(self):
        queryset = super().get_queryset()

        # 🔍 SEARCH QUERY (works for all roles)
        q = self.request.GET.get('q', '').strip()
        if q:
            queryset = queryset.filter(
                Q(title__icontains=q) |
                Q(author__icontains=q) |
                Q(isbn__icontains=q) |
                Q(category__icontains=q) |
                Q(book_class__icontains=q)
            )

        # Admins and librarians can see the complete catalog.
        if _is_library_staff(self.request.user):
            selected_category = self.request.GET.get('category', '')
            if selected_category:
                queryset = queryset.filter(category=selected_category)
            return self._apply_sort(queryset)

        # Students only see academic books for their own class and
        # extra/other books from any class.
        if self.request.user.role == 'STUDENT':
            student_class = _student_class_number(self.request.user)
            visible_books = Q(category='OTHER')
            if student_class:
                visible_books |= Q(
                    category='ACADEMIC',
                    book_class=student_class,
                )
            queryset = queryset.filter(visible_books)

            selected_category = self.request.GET.get('category', '')
            if selected_category in ('ACADEMIC', 'OTHER'):
                queryset = queryset.filter(category=selected_category)

            return self._apply_sort(queryset)

        # Teachers can choose a class and category from the catalog.
        selected_class = self.request.GET.get('class')
        selected_category = self.request.GET.get('category')

        if selected_class and selected_class != 'ALL':
            queryset = queryset.filter(
                Q(book_class=selected_class) | Q(book_class='ALL')
            )

        if selected_category:
            queryset = queryset.filter(category=selected_category)

        return self._apply_sort(queryset)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Search query — always available
        context['search_query'] = self.request.GET.get('q', '').strip()
        context['can_manage_books'] = _is_library_staff(self.request.user)
        context['sort_options'] = [
            (value, label) for value, (_, label) in SORT_OPTIONS.items()
        ]
        context['selected_sort'] = self.request.GET.get('sort', 'title')
        if context['selected_sort'] not in SORT_OPTIONS:
            context['selected_sort'] = 'title'

        if context['can_manage_books']:
            context['category_choices'] = [
                ('ACADEMIC', 'Academic / Textbook'),
                ('OTHER', 'Extra / Other Books'),
            ]
            context['selected_category'] = self.request.GET.get(
                'category', ''
            )
            context['show_class_filter'] = False
            return context

        # Filter choices — only for students/teachers.
        if not context['can_manage_books']:
            if self.request.user.role == 'STUDENT':
                context['category_choices'] = [
                    ('ACADEMIC', 'Academic / Textbook'),
                    ('OTHER', 'Extra / Other Books'),
                ]
                context['selected_category'] = self.request.GET.get(
                    'category', ''
                )
                context['student_class'] = _student_class_number(
                    self.request.user
                )
                context['show_class_filter'] = False
                return context

            default_class = 'ALL'
            context['class_choices'] = Book.CLASS_CHOICES
            context['category_choices'] = Book.CATEGORY_CHOICES
            context['selected_class'] = self.request.GET.get('class', default_class)
            context['selected_category'] = self.request.GET.get('category', '')
            context['show_class_filter'] = True

        return context


# ==========================================
# ADMIN VIEWS
# ==========================================
class BookCreateView(LoginRequiredMixin, AdminLibrarianMixin, CreateView):
    model = Book
    form_class = BookForm
    template_name = 'library/book_form.html'
    success_url = reverse_lazy('library:book_list')

    def get_initial(self):
        initial = super().get_initial()
        category = self.request.GET.get('category', '')
        valid_categories = {value for value, _ in Book.CATEGORY_CHOICES}
        if category in valid_categories:
            initial['category'] = category
        return initial


class IssueListView(LoginRequiredMixin, AdminLibrarianMixin, ListView):
    model = BookIssue
    template_name = 'library/issue_list.html'
    context_object_name = 'issues'
    ordering = ['-issue_date']


class ReturnBookView(LoginRequiredMixin, AdminLibrarianMixin, UpdateView):
    model = BookIssue
    form_class = ReturnBookForm
    template_name = 'library/return_form.html'
    success_url = reverse_lazy('library:issue_list')

    def form_valid(self, form):
        messages.success(self.request, "Book returned! Fine calculated automatically.")
        return super().form_valid(form)


# ==========================================
# BORROW BOOK (Student/Teacher)
# ==========================================
class BorrowBookView(LoginRequiredMixin, CreateView):
    model = BookIssue
    form_class = BorrowBookForm
    template_name = 'library/borrow_form.html'

    def dispatch(self, request, *args, **kwargs):
        self.book = get_object_or_404(Book, pk=kwargs['pk'])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['book'] = self.book
        return context

    def form_valid(self, form):
        user = self.request.user

        # Max 2 books
        if BookIssue.objects.filter(student=user, status='ISSUED').count() >= 2:
            messages.error(self.request, "❌ You already have 2 books. Return one first.")
            return redirect('library:book_list')

        if self.book.available_copies <= 0:
            messages.error(self.request, "❌ This book is out of stock.")
            return redirect('library:book_list')

        issue = form.save(commit=False)
        issue.book = self.book
        issue.student = user
        issue.save()

        messages.success(self.request, f"✅ Successfully rented '{self.book.title}'!")
        return redirect('library:my_books')


# ==========================================
# MY BORROWED BOOKS & STUDENT RETURN
# ==========================================
class MyIssuedBooksView(LoginRequiredMixin, ListView):
    template_name = 'library/my_books.html'
    context_object_name = 'issues'

    def get_queryset(self):
        return BookIssue.objects.filter(
            student=self.request.user
        ).order_by('-issue_date')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        ctx['currently_holding'] = qs.filter(status='ISSUED').count()
        ctx['total_fines'] = sum(qs.values_list('fine_amount', flat=True))
        return ctx


class StudentReturnBookView(LoginRequiredMixin, View):
    def post(self, request, pk):
        issue = get_object_or_404(BookIssue, pk=pk, student=request.user)

        if issue.status == 'RETURNED':
            messages.warning(request, "This book is already returned.")
        else:
            issue.return_date = timezone.localdate()
            issue.save()

            if issue.fine_amount > 0:
                messages.warning(
                    request,
                    f"Book returned! A fine of Rs. {issue.fine_amount} has been added."
                )
            else:
                messages.success(request, "✅ Book returned successfully. No fine applied.")

        return redirect('library:my_books')
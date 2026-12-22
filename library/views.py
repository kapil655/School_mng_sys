from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, CreateView, UpdateView, View
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
from .models import Book, BookIssue
from .forms import BookForm, BorrowBookForm, ReturnBookForm


class AdminLibrarianMixin(UserPassesTestMixin):
    def test_func(self):
        return getattr(self.request.user, 'role', '') in (
            'ADMIN', 'SUPER_ADMIN', 'LIBRARIAN'
        ) or self.request.user.is_superuser

    def handle_no_permission(self):
        return redirect('accounts:dashboard')


# ==========================================
# COMBINED BOOK LIST (Admin + Student + Teacher)
# ==========================================
class BookListView(LoginRequiredMixin, ListView):
    model = Book
    template_name = 'library/book_list.html'
    context_object_name = 'books'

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

        # If Admin, show all books without further filter
        if self.request.user.role == 'ADMIN' or self.request.user.is_superuser:
            return queryset

        # If Student/Teacher, apply class + category filters
        selected_class = self.request.GET.get('class')
        selected_category = self.request.GET.get('category')

        if (not selected_class
                and hasattr(self.request.user, 'student_profile')
                and self.request.user.student_profile.section):
            class_name = self.request.user.student_profile.section.class_obj.name
            selected_class = ''.join(filter(str.isdigit, class_name))

        if selected_class and selected_class != 'ALL':
            queryset = queryset.filter(
                Q(book_class=selected_class) | Q(book_class='ALL')
            )

        if selected_category:
            queryset = queryset.filter(category=selected_category)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Search query — always available
        context['search_query'] = self.request.GET.get('q', '').strip()

        # Filter choices — only for students/teachers
        if self.request.user.role != 'ADMIN' and not self.request.user.is_superuser:
            default_class = 'ALL'
            if (hasattr(self.request.user, 'student_profile')
                    and self.request.user.student_profile.section):
                class_name = self.request.user.student_profile.section.class_obj.name
                default_class = ''.join(filter(str.isdigit, class_name))

            context['class_choices'] = Book.CLASS_CHOICES
            context['category_choices'] = Book.CATEGORY_CHOICES
            context['selected_class'] = self.request.GET.get('class', default_class)
            context['selected_category'] = self.request.GET.get('category', '')

        return context


# ==========================================
# ADMIN VIEWS
# ==========================================
class BookCreateView(LoginRequiredMixin, AdminLibrarianMixin, CreateView):
    model = Book
    form_class = BookForm
    template_name = 'library/book_form.html'
    success_url = reverse_lazy('library:book_list')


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
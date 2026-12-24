import csv
import re
import uuid
from datetime import timedelta
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import (
    ListView, CreateView, UpdateView, DeleteView, View, TemplateView,
)
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.contrib import messages
from django.utils import timezone
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse

from accounts.models import User
from notifications.models import Notification
from notifications.services import create_notification
from .models import (
    Author, Book, BookCategory, BookIssue, FinePayment, Publisher,
)
from .forms import (
    AuthorForm, BookCategoryForm, BookForm, BorrowBookForm,
    FinePaymentForm, IssueBookForm, LibraryMemberForm,
    LibraryMemberUpdateForm, PublisherForm, ReturnBookForm,
)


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


def _is_librarian(user):
    return user.is_superuser or user.role in ('ADMIN', 'SUPER_ADMIN', 'LIBRARIAN')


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


class LibrarianRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return _is_librarian(self.request.user)

    def handle_no_permission(self):
        messages.error(self.request, "Librarian access only.")
        if not self.request.user.is_authenticated:
            return redirect('accounts:login')
        return redirect('accounts:dashboard')


# ==========================================
# LIBRARIAN DASHBOARD
# ==========================================
class LibrarianDashboardView(LoginRequiredMixin, LibrarianRequiredMixin, TemplateView):
    template_name = 'library/librarian_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        active_issues = BookIssue.objects.filter(status=BookIssue.Status.ISSUED)
        overdue = active_issues.filter(due_date__lt=today)
        upcoming = active_issues.filter(
            due_date__gte=today,
            due_date__lte=today + timedelta(days=7),
        )

        context.update({
            'total_books': Book.objects.count(),
            'available_books': sum(
                Book.objects.values_list('available_copies', flat=True)
            ),
            'issued_books': active_issues.count(),
            'total_members': User.objects.filter(
                role__in=['STUDENT', 'TEACHER'], is_active=True
            ).count(),
            'overdue_books': overdue.count(),
            'pending_fines': sum(
                (issue.fine_remaining for issue in
                 BookIssue.objects.filter(fine_amount__gt=0)),
                Decimal('0'),
            ),
            'recent_transactions': BookIssue.objects.select_related(
                'book', 'student'
            ).order_by('-created_at')[:8],
            'recent_books': Book.objects.order_by('-created_at')[:8],
            'overdue_list': overdue.select_related(
                'book', 'student'
            ).order_by('due_date')[:10],
            'upcoming_returns': upcoming.select_related(
                'book', 'student'
            ).order_by('due_date')[:10],
            'recent_notifications': Notification.objects.filter(
                recipient=self.request.user
            ).order_by('-created_at')[:8],
            'today': today,
        })
        return context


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
            context['category_choices'] = Book.CATEGORY_CHOICES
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


class BookUpdateView(LoginRequiredMixin, AdminLibrarianMixin, UpdateView):
    model = Book
    form_class = BookForm
    template_name = 'library/book_form.html'
    success_url = reverse_lazy('library:book_list')

    def form_valid(self, form):
        messages.success(self.request, "Book details updated.")
        return super().form_valid(form)


class BookDeleteView(LoginRequiredMixin, AdminLibrarianMixin, DeleteView):
    model = Book
    template_name = 'library/book_confirm_delete.html'
    success_url = reverse_lazy('library:book_list')

    def form_valid(self, form):
        if self.object.bookissue_set.filter(status=BookIssue.Status.ISSUED).exists():
            messages.error(self.request, "Cannot delete a book with active issues.")
            return redirect(self.success_url)
        messages.success(self.request, "Book deleted.")
        return super().form_valid(form)


class IssueListView(LoginRequiredMixin, AdminLibrarianMixin, ListView):
    model = BookIssue
    template_name = 'library/issue_list.html'
    context_object_name = 'issues'
    ordering = ['-issue_date']
    paginate_by = 25

    def get_queryset(self):
        queryset = BookIssue.objects.select_related(
            'book', 'student'
        ).order_by('-issue_date', '-pk')
        status = self.request.GET.get('status', '')
        member = self.request.GET.get('member', '')
        book = self.request.GET.get('book', '')
        date_from = self.request.GET.get('from', '')
        date_to = self.request.GET.get('to', '')
        if status:
            queryset = queryset.filter(status=status)
        if member:
            queryset = queryset.filter(student_id=member)
        if book:
            queryset = queryset.filter(book_id=book)
        if date_from:
            queryset = queryset.filter(issue_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(issue_date__lte=date_to)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['members'] = User.objects.filter(
            role__in=['STUDENT', 'TEACHER']
        ).order_by('first_name')
        context['books'] = Book.objects.order_by('title')
        context['statuses'] = BookIssue.Status.choices
        context['selected'] = {
            'status': self.request.GET.get('status', ''),
            'member': self.request.GET.get('member', ''),
            'book': self.request.GET.get('book', ''),
            'from': self.request.GET.get('from', ''),
            'to': self.request.GET.get('to', ''),
        }
        return context


class IssueBookView(LoginRequiredMixin, AdminLibrarianMixin, CreateView):
    model = BookIssue
    form_class = IssueBookForm
    template_name = 'library/issue_form.html'
    success_url = reverse_lazy('library:issue_list')

    def form_valid(self, form):
        with transaction.atomic():
            book = Book.objects.select_for_update().get(pk=form.cleaned_data['book'].pk)
            if book.status != Book.Status.ACTIVE or book.available_copies <= 0:
                messages.error(self.request, "This book is not available.")
                return redirect('library:issue_book')
            if BookIssue.objects.filter(
                student=form.cleaned_data['student'],
                status=BookIssue.Status.ISSUED,
            ).count() >= 2:
                messages.error(self.request, "This member already has 2 issued books.")
                return redirect('library:issue_book')

            issue = form.save(commit=False)
            issue.processed_by = self.request.user
            issue.receipt_number = f"LIB-{uuid.uuid4().hex[:12]}"
            issue.save()
            Book.objects.filter(pk=book.pk).update(
                available_copies=F('available_copies') - 1
            )

        create_notification(
            issue.student,
            "Book issued",
            f"{book.title} was issued. Due date: {issue.due_date}.",
            url='/library/my-books/',
        )
        create_notification(
            self.request.user,
            "Book issue recorded",
            f"Issued {book.title} to {issue.student.get_full_name()}.",
            url=f'/library/issues/{issue.pk}/receipt/',
        )
        messages.success(self.request, "Book issued successfully.")
        return redirect('library:issue_receipt', pk=issue.pk)


class ReturnBookView(LoginRequiredMixin, AdminLibrarianMixin, UpdateView):
    model = BookIssue
    form_class = ReturnBookForm
    template_name = 'library/return_form.html'
    success_url = reverse_lazy('library:issue_list')

    def form_valid(self, form):
        condition = form.cleaned_data['condition']
        with transaction.atomic():
            issue = BookIssue.objects.select_for_update().select_related(
                'book'
            ).get(pk=self.object.pk)
            if issue.status != BookIssue.Status.ISSUED:
                messages.error(self.request, "This transaction is already closed.")
                return redirect('library:issue_list')

            issue.return_date = form.cleaned_data['return_date']
            issue.condition_notes = form.cleaned_data['condition_notes']
            issue.processed_by = self.request.user
            issue.status = condition
            issue.calculate_fine(issue.return_date)
            issue.save()

            book = Book.objects.select_for_update().get(pk=issue.book_id)
            if condition == BookIssue.Status.RETURNED:
                Book.objects.filter(pk=book.pk).update(
                    available_copies=F('available_copies') + 1
                )
            elif condition == BookIssue.Status.LOST:
                Book.objects.filter(pk=book.pk).update(
                    total_copies=F('total_copies') - 1
                )

        create_notification(
            issue.student,
            "Book return processed",
            f"{issue.book.title} return was processed.",
            url='/library/my-books/',
        )
        messages.success(self.request, "Book return processed.")
        return redirect('library:issue_receipt', pk=issue.pk)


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
        with transaction.atomic():
            book = Book.objects.select_for_update().get(pk=self.book.pk)
            if book.status != Book.Status.ACTIVE or book.available_copies <= 0:
                messages.error(self.request, "This book is out of stock.")
                return redirect('library:book_list')
            if BookIssue.objects.filter(
                student=user, status=BookIssue.Status.ISSUED
            ).count() >= 2:
                messages.error(self.request, "You already have 2 books. Return one first.")
                return redirect('library:book_list')

            issue = form.save(commit=False)
            issue.book = book
            issue.student = user
            issue.receipt_number = f"LIB-{uuid.uuid4().hex[:12]}"
            issue.save()
            Book.objects.filter(pk=book.pk).update(
                available_copies=F('available_copies') - 1
            )

        messages.success(self.request, f"Successfully rented '{book.title}'!")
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
        with transaction.atomic():
            issue = get_object_or_404(
                BookIssue.objects.select_for_update().select_related('book'),
                pk=pk,
                student=request.user,
            )
            if issue.status != BookIssue.Status.ISSUED:
                messages.warning(request, "This book is already returned.")
                return redirect('library:my_books')
            issue.return_date = timezone.localdate()
            issue.calculate_fine(issue.return_date)
            issue.status = BookIssue.Status.RETURNED
            issue.save()
            Book.objects.filter(pk=issue.book_id).update(
                available_copies=F('available_copies') + 1
            )

        if issue.fine_amount > 0:
            messages.warning(
                request,
                f"Book returned! A fine of Rs. {issue.fine_amount} has been added."
            )
        else:
            messages.success(request, "Book returned successfully. No fine applied.")
        return redirect('library:my_books')


# ==========================================
# LIBRARY MEMBERS
# ==========================================
class MemberListView(LoginRequiredMixin, LibrarianRequiredMixin, ListView):
    template_name = 'library/member_list.html'
    context_object_name = 'members'
    paginate_by = 25

    def get_queryset(self):
                queryset = User.objects.filter(
                    role__in=['STUDENT', 'TEACHER']
                ).order_by('first_name', 'last_name')
                query = self.request.GET.get('q', '').strip()
                role = self.request.GET.get('role', '')
                active = self.request.GET.get('active', '')
                if query:
                    queryset = queryset.filter(
                        Q(first_name__icontains=query)
                        | Q(last_name__icontains=query)
                        | Q(email__icontains=query)
                        | Q(phone__icontains=query)
                    )
                if role in ('STUDENT', 'TEACHER'):
                    queryset = queryset.filter(role=role)
                if active == '1':
                    queryset = queryset.filter(is_active=True)
                elif active == '0':
                    queryset = queryset.filter(is_active=False)
                return queryset

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                context['selected'] = {
                    'q': self.request.GET.get('q', ''),
                    'role': self.request.GET.get('role', ''),
                    'active': self.request.GET.get('active', ''),
                }
                return context


class MemberCreateView(LoginRequiredMixin, LibrarianRequiredMixin, CreateView):
    model = User
    form_class = LibraryMemberForm
    template_name = 'library/member_form.html'
    success_url = reverse_lazy('library:member_list')

    def form_valid(self, form):
                messages.success(self.request, "Library member registered.")
                return super().form_valid(form)


class MemberUpdateView(LoginRequiredMixin, LibrarianRequiredMixin, UpdateView):
    model = User
    form_class = LibraryMemberUpdateForm
    template_name = 'library/member_form.html'
    success_url = reverse_lazy('library:member_list')

    def get_queryset(self):
                return User.objects.filter(role__in=['STUDENT', 'TEACHER'])

    def form_valid(self, form):
                messages.success(self.request, "Member details updated.")
                return super().form_valid(form)


class MemberDetailView(LoginRequiredMixin, LibrarianRequiredMixin, TemplateView):
    template_name = 'library/member_detail.html'

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                member = get_object_or_404(
                    User.objects.filter(role__in=['STUDENT', 'TEACHER']),
                    pk=self.kwargs['pk'],
                )
                issues = BookIssue.objects.filter(student=member).select_related(
                    'book'
                ).order_by('-issue_date')
                context.update({
                    'member': member,
                    'issues': issues,
                    'active_issues': issues.filter(status=BookIssue.Status.ISSUED),
                    'fine_issues': issues.filter(fine_amount__gt=0),
                })
                return context


class MemberToggleView(LoginRequiredMixin, LibrarianRequiredMixin, View):
    def post(self, request, pk):
                member = get_object_or_404(
                    User.objects.filter(role__in=['STUDENT', 'TEACHER']),
                    pk=pk,
                )
                member.is_active = not member.is_active
                member.save(update_fields=['is_active'])
                messages.success(
                    request,
                    f"Membership {'activated' if member.is_active else 'deactivated'}.",
                )
                return redirect('library:member_list')


# ==========================================
# FINES
# ==========================================
class FineListView(LoginRequiredMixin, LibrarianRequiredMixin, ListView):
    template_name = 'library/fine_list.html'
    context_object_name = 'issues'
    paginate_by = 25

    def get_queryset(self):
                queryset = BookIssue.objects.filter(
                    fine_amount__gt=0
                ).select_related('book', 'student').order_by('-updated_at')
                status = self.request.GET.get('status', '')
                if status == 'PENDING':
                    queryset = [
                        issue for issue in queryset if issue.fine_remaining > 0
                    ]
                elif status == 'PAID':
                    queryset = [
                        issue for issue in queryset if issue.fine_status == 'PAID'
                    ]
                return queryset

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                context['selected_status'] = self.request.GET.get('status', '')
                context['pending_fines'] = sum(
                    (issue.fine_remaining for issue in
                     BookIssue.objects.filter(fine_amount__gt=0)),
                    Decimal('0'),
                )
                return context


class FinePaymentView(LoginRequiredMixin, LibrarianRequiredMixin, CreateView):
    model = FinePayment
    form_class = FinePaymentForm
    template_name = 'library/fine_payment_form.html'

    def dispatch(self, request, *args, **kwargs):
                self.issue = get_object_or_404(
                    BookIssue.objects.select_related('book', 'student'),
                    pk=kwargs['pk'],
                )
                return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                context['issue'] = self.issue
                return context

    def form_valid(self, form):
                amount = form.cleaned_data['amount']
                status = form.cleaned_data['status']
                with transaction.atomic():
                    issue = BookIssue.objects.select_for_update().get(pk=self.issue.pk)
                    remaining = issue.fine_remaining
                    if status == FinePayment.Status.PAID and amount > remaining:
                        form.add_error('amount', "Payment exceeds the remaining fine.")
                        return self.form_invalid(form)
                    if status == FinePayment.Status.WAIVED:
                        amount = remaining
                    if amount <= 0:
                        form.add_error('amount', "Fine is already settled.")
                        return self.form_invalid(form)

                    payment = form.save(commit=False)
                    payment.issue = issue
                    payment.amount = amount
                    payment.paid_by = self.request.user
                    payment.receipt_number = f"FINE-{uuid.uuid4().hex[:12]}"
                    payment.save()
                create_notification(
                    self.issue.student,
                    "Fine payment updated",
                    f"Fine for {self.issue.book.title} was updated.",
                    url='/library/my-books/',
                )
                messages.success(self.request, "Fine payment recorded.")
                return redirect('library:fine_receipt', pk=payment.pk)


class FineReceiptView(LoginRequiredMixin, LibrarianRequiredMixin, TemplateView):
    template_name = 'library/fine_receipt.html'

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                context['payment'] = get_object_or_404(
                    FinePayment.objects.select_related(
                        'issue__book', 'issue__student', 'paid_by'
                    ),
                    pk=self.kwargs['pk'],
                )
                return context


class IssueReceiptView(LoginRequiredMixin, LibrarianRequiredMixin, TemplateView):
    template_name = 'library/issue_receipt.html'

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                context['issue'] = get_object_or_404(
                    BookIssue.objects.select_related(
                        'book', 'student', 'processed_by'
                    ),
                    pk=self.kwargs['pk'],
                )
                return context


# ==========================================
# CATALOG MANAGEMENT
# ==========================================
class CatalogListMixin:
    template_name = 'library/catalog_list.html'
    paginate_by = 25

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                context['catalog_name'] = self.catalog_name
                context['create_url'] = self.create_url
                context['edit_url'] = self.edit_url
                context['delete_url'] = self.delete_url
                return context


class AuthorListView(LoginRequiredMixin, LibrarianRequiredMixin, CatalogListMixin, ListView):
    model = Author
    context_object_name = 'items'
    catalog_name = 'Authors'
    create_url = 'library:author_add'
    edit_url = 'library:author_edit'
    delete_url = 'library:author_delete'


class AuthorCreateView(LoginRequiredMixin, LibrarianRequiredMixin, CreateView):
    model = Author
    form_class = AuthorForm
    template_name = 'library/catalog_form.html'
    success_url = reverse_lazy('library:author_list')


class AuthorUpdateView(LoginRequiredMixin, LibrarianRequiredMixin, UpdateView):
    model = Author
    form_class = AuthorForm
    template_name = 'library/catalog_form.html'
    success_url = reverse_lazy('library:author_list')


class AuthorDeleteView(LoginRequiredMixin, LibrarianRequiredMixin, DeleteView):
    model = Author
    template_name = 'library/catalog_confirm_delete.html'
    success_url = reverse_lazy('library:author_list')


class PublisherListView(LoginRequiredMixin, LibrarianRequiredMixin, CatalogListMixin, ListView):
    model = Publisher
    context_object_name = 'items'
    catalog_name = 'Publishers'
    create_url = 'library:publisher_add'
    edit_url = 'library:publisher_edit'
    delete_url = 'library:publisher_delete'


class PublisherCreateView(LoginRequiredMixin, LibrarianRequiredMixin, CreateView):
    model = Publisher
    form_class = PublisherForm
    template_name = 'library/catalog_form.html'
    success_url = reverse_lazy('library:publisher_list')


class PublisherUpdateView(LoginRequiredMixin, LibrarianRequiredMixin, UpdateView):
    model = Publisher
    form_class = PublisherForm
    template_name = 'library/catalog_form.html'
    success_url = reverse_lazy('library:publisher_list')


class PublisherDeleteView(LoginRequiredMixin, LibrarianRequiredMixin, DeleteView):
    model = Publisher
    template_name = 'library/catalog_confirm_delete.html'
    success_url = reverse_lazy('library:publisher_list')


class CategoryListView(LoginRequiredMixin, LibrarianRequiredMixin, CatalogListMixin, ListView):
    model = BookCategory
    context_object_name = 'items'
    catalog_name = 'Categories'
    create_url = 'library:category_add'
    edit_url = 'library:category_edit'
    delete_url = 'library:category_delete'


class CategoryCreateView(LoginRequiredMixin, LibrarianRequiredMixin, CreateView):
    model = BookCategory
    form_class = BookCategoryForm
    template_name = 'library/catalog_form.html'
    success_url = reverse_lazy('library:category_list')


class CategoryUpdateView(LoginRequiredMixin, LibrarianRequiredMixin, UpdateView):
    model = BookCategory
    form_class = BookCategoryForm
    template_name = 'library/catalog_form.html'
    success_url = reverse_lazy('library:category_list')


class CategoryDeleteView(LoginRequiredMixin, LibrarianRequiredMixin, DeleteView):
    model = BookCategory
    template_name = 'library/catalog_confirm_delete.html'
    success_url = reverse_lazy('library:category_list')


# ==========================================
# REPORTS AND NOTIFICATIONS
# ==========================================
class LibraryReportView(LoginRequiredMixin, LibrarianRequiredMixin, TemplateView):
    template_name = 'library/report_list.html'

    def get_report_rows(self, report):
                if report == 'available':
                    return Book.objects.filter(available_copies__gt=0)
                if report == 'issued':
                    return BookIssue.objects.filter(status=BookIssue.Status.ISSUED)
                if report == 'returned':
                    return BookIssue.objects.filter(status=BookIssue.Status.RETURNED)
                if report == 'overdue':
                    return BookIssue.objects.filter(
                        status=BookIssue.Status.ISSUED,
                        due_date__lt=timezone.localdate(),
                    )
                if report == 'lost':
                    return BookIssue.objects.filter(status=BookIssue.Status.LOST)
                if report == 'damaged':
                    return BookIssue.objects.filter(status=BookIssue.Status.DAMAGED)
                if report == 'most_borrowed':
                    return Book.objects.annotate(
                        issue_count=Count('bookissue')
                    ).order_by('-issue_count', 'title')
                if report == 'members':
                    return User.objects.filter(
                        role__in=['STUDENT', 'TEACHER']
                    ).order_by('role', 'first_name')
                if report == 'fines':
                    return BookIssue.objects.filter(fine_amount__gt=0)
                return Book.objects.all()

    def get_context_data(self, **kwargs):
                context = super().get_context_data(**kwargs)
                report = self.request.GET.get('report', 'books')
                rows = self.get_report_rows(report)
                context.update({
                    'report': report,
                    'rows': rows[:250],
                    'report_choices': [
                        ('books', 'Total Books'),
                        ('available', 'Available Books'),
                        ('issued', 'Issued Books'),
                        ('returned', 'Returned Books'),
                        ('overdue', 'Overdue Books'),
                        ('lost', 'Lost Books'),
                        ('damaged', 'Damaged Books'),
                        ('most_borrowed', 'Most Borrowed Books'),
                        ('members', 'Member Borrowing Report'),
                        ('fines', 'Fine Collection Report'),
                    ],
                })
                return context

    def get(self, request, *args, **kwargs):
                if request.GET.get('export') == 'csv':
                    report = request.GET.get('report', 'books')
                    rows = self.get_report_rows(report)
                    response = HttpResponse(content_type='text/csv')
                    response['Content-Disposition'] = (
                        f'attachment; filename="library-{report}.csv"'
                    )
                    writer = csv.writer(response)
                    writer.writerow(['Report', report])
                    if report in ('issued', 'returned', 'overdue', 'lost', 'damaged', 'fines'):
                        writer.writerow(['Book', 'Member', 'Issue Date', 'Due Date', 'Status', 'Fine'])
                        for issue in rows:
                            writer.writerow([
                                issue.book.title,
                                issue.student.get_full_name(),
                                issue.issue_date,
                                issue.due_date,
                                issue.status,
                                issue.fine_amount,
                            ])
                    elif report == 'most_borrowed':
                        writer.writerow(['Book', 'Issue Count', 'Available Copies'])
                        for book in rows:
                            writer.writerow([book.title, book.issue_count, book.available_copies])
                    elif report == 'members':
                        writer.writerow(['Name', 'Email', 'Role', 'Active'])
                        for member in rows:
                            writer.writerow([
                                member.get_full_name(),
                                member.email,
                                member.role,
                                member.is_active,
                            ])
                    else:
                        writer.writerow(['Title', 'Author', 'ISBN', 'Total', 'Available', 'Status'])
                        for book in rows:
                            writer.writerow([
                                book.title,
                                book.author,
                                book.isbn,
                                book.total_copies,
                                book.available_copies,
                                book.status,
                            ])
                    return response
                return super().get(request, *args, **kwargs)


class LibraryNotificationsView(LoginRequiredMixin, LibrarianRequiredMixin, ListView):
    template_name = 'library/notification_list.html'
    context_object_name = 'notifications'
    paginate_by = 25

    def get_queryset(self):
        return Notification.objects.filter(
            recipient=self.request.user
        ).order_by('-created_at')


class LibrarianProfileView(LoginRequiredMixin, LibrarianRequiredMixin, View):
    def get(self, request):
        return redirect('accounts:profile')
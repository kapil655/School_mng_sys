from django.urls import path
from . import views

app_name = 'library'

urlpatterns = [
    path('', views.LibrarianDashboardView.as_view(), name='dashboard'),

    # Catalog
    path('books/', views.BookListView.as_view(), name='book_list'),
    path('books/add/', views.BookCreateView.as_view(), name='book_add'),
    path('books/<int:pk>/edit/', views.BookUpdateView.as_view(), name='book_edit'),
    path('books/<int:pk>/delete/', views.BookDeleteView.as_view(), name='book_delete'),
    path('books/<int:pk>/rent/', views.BorrowBookView.as_view(), name='borrow_book'),

    # Transactions
    path('issues/', views.IssueListView.as_view(), name='issue_list'),
    path('issues/add/', views.IssueBookView.as_view(), name='issue_book'),
    path('issues/<int:pk>/return/', views.ReturnBookView.as_view(), name='book_return'),
    path('issues/<int:pk>/receipt/', views.IssueReceiptView.as_view(), name='issue_receipt'),
    path('my-books/', views.MyIssuedBooksView.as_view(), name='my_books'),
    path('issues/<int:pk>/student-return/', views.StudentReturnBookView.as_view(), name='student_return_book'),

    # Members
    path('members/', views.MemberListView.as_view(), name='member_list'),
    path('members/add/', views.MemberCreateView.as_view(), name='member_add'),
    path('members/<int:pk>/', views.MemberDetailView.as_view(), name='member_detail'),
    path('members/<int:pk>/edit/', views.MemberUpdateView.as_view(), name='member_edit'),
    path('members/<int:pk>/toggle/', views.MemberToggleView.as_view(), name='member_toggle'),

    # Fines
    path('fines/', views.FineListView.as_view(), name='fine_list'),
    path('fines/<int:pk>/pay/', views.FinePaymentView.as_view(), name='fine_pay'),
    path('fines/receipts/<int:pk>/', views.FineReceiptView.as_view(), name='fine_receipt'),

    # Catalog management
    path('authors/', views.AuthorListView.as_view(), name='author_list'),
    path('authors/add/', views.AuthorCreateView.as_view(), name='author_add'),
    path('authors/<int:pk>/edit/', views.AuthorUpdateView.as_view(), name='author_edit'),
    path('authors/<int:pk>/delete/', views.AuthorDeleteView.as_view(), name='author_delete'),
    path('publishers/', views.PublisherListView.as_view(), name='publisher_list'),
    path('publishers/add/', views.PublisherCreateView.as_view(), name='publisher_add'),
    path('publishers/<int:pk>/edit/', views.PublisherUpdateView.as_view(), name='publisher_edit'),
    path('publishers/<int:pk>/delete/', views.PublisherDeleteView.as_view(), name='publisher_delete'),
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/add/', views.CategoryCreateView.as_view(), name='category_add'),
    path('categories/<int:pk>/edit/', views.CategoryUpdateView.as_view(), name='category_edit'),
    path('categories/<int:pk>/delete/', views.CategoryDeleteView.as_view(), name='category_delete'),

    # Reports and notifications
    path('reports/', views.LibraryReportView.as_view(), name='reports'),
    path('notifications/', views.LibraryNotificationsView.as_view(), name='notifications'),
    path('profile/', views.LibrarianProfileView.as_view(), name='profile'),
]
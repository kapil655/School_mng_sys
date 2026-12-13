from django.urls import path
from . import views

app_name = 'library'

urlpatterns = [
    path('books/', views.BookListView.as_view(), name='book_list'),
    path('books/add/', views.BookCreateView.as_view(), name='book_add'),
    path('books/<int:pk>/rent/', views.BorrowBookView.as_view(), name='borrow_book'),
    path('issues/', views.IssueListView.as_view(), name='issue_list'),
    path('issues/<int:pk>/return/', views.ReturnBookView.as_view(), name='book_return'),
    path('my-books/', views.MyIssuedBooksView.as_view(), name='my_books'),
    path('issues/<int:pk>/student-return/', views.StudentReturnBookView.as_view(), name='student_return_book'),
]
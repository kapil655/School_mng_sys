from django import forms
from .models import Book, BookIssue
from datetime import timedelta
from django.utils import timezone

class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ['title', 'author', 'isbn', 'total_copies', 'book_class', 'category']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'author': forms.TextInput(attrs={'class': 'form-control'}),
            'isbn': forms.TextInput(attrs={'class': 'form-control'}),
            'total_copies': forms.NumberInput(attrs={'class': 'form-control'}),
            'book_class': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
        }

class BorrowBookForm(forms.ModelForm):
    class Meta:
        model = BookIssue
        fields = ['phone_number', 'due_date']
        widgets = {
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '98XXXXXXXX'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Default due date is 7 days from today
        if not self.instance.pk:
            self.fields['due_date'].initial = timezone.localdate() + timedelta(days=7)

class ReturnBookForm(forms.ModelForm):
    class Meta:
        model = BookIssue
        fields = ['return_date']
        widgets = {
            'return_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }   
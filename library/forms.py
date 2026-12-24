from django import forms
from django.utils import timezone

from accounts.models import User
from .models import (
    Author, Book, BookCategory, BookIssue, FinePayment, Publisher,
)
from datetime import timedelta

class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = [
            'title', 'author', 'author_obj', 'isbn', 'total_copies',
            'book_class', 'category', 'category_obj', 'publisher',
            'publisher_obj', 'edition', 'publication_year', 'language',
            'shelf_number', 'cover_image', 'description', 'status',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'author': forms.TextInput(attrs={'class': 'form-control'}),
            'author_obj': forms.Select(attrs={'class': 'form-select'}),
            'isbn': forms.TextInput(attrs={'class': 'form-control'}),
            'total_copies': forms.NumberInput(attrs={'class': 'form-control'}),
            'book_class': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'category_obj': forms.Select(attrs={'class': 'form-select'}),
            'publisher': forms.TextInput(attrs={'class': 'form-control'}),
            'publisher_obj': forms.Select(attrs={'class': 'form-select'}),
            'edition': forms.TextInput(attrs={'class': 'form-control'}),
            'publication_year': forms.NumberInput(attrs={'class': 'form-control'}),
            'language': forms.TextInput(attrs={'class': 'form-control'}),
            'shelf_number': forms.TextInput(attrs={'class': 'form-control'}),
            'cover_image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].required = False

    def clean_publication_year(self):
        year = self.cleaned_data.get('publication_year')
        if year and (year < 1000 or year > timezone.localdate().year + 1):
            raise forms.ValidationError("Enter a valid publication year.")
        return year

    def clean_status(self):
        return self.cleaned_data.get('status') or Book.Status.ACTIVE

    def save(self, commit=True):
        book = super().save(commit=False)
        if book.author_obj:
            book.author = book.author_obj.name
        if book.publisher_obj:
            book.publisher = book.publisher_obj.name
        if commit:
            book.save()
        return book


class AuthorForm(forms.ModelForm):
    class Meta:
        model = Author
        fields = ['name']
        widgets = {'name': forms.TextInput(attrs={'class': 'form-control'})}


class PublisherForm(forms.ModelForm):
    class Meta:
        model = Publisher
        fields = ['name']
        widgets = {'name': forms.TextInput(attrs={'class': 'form-control'})}


class BookCategoryForm(forms.ModelForm):
    class Meta:
        model = BookCategory
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class LibraryMemberForm(forms.ModelForm):
    password1 = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
    )
    password2 = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'role']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role'].choices = [
            ('STUDENT', 'Student'),
            ('TEACHER', 'Teacher'),
        ]

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_password2(self):
        password1 = self.cleaned_data.get('password1')
        password2 = self.cleaned_data.get('password2')
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Passwords do not match.")
        return password2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class LibraryMemberUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'is_active']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class IssueBookForm(forms.ModelForm):
    class Meta:
        model = BookIssue
        fields = ['student', 'book', 'phone_number', 'issue_date', 'due_date']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'book': forms.Select(attrs={'class': 'form-select'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'issue_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = User.objects.filter(
            role__in=['STUDENT', 'TEACHER'], is_active=True
        ).order_by('first_name', 'last_name')
        self.fields['book'].queryset = Book.objects.filter(
            status=Book.Status.ACTIVE, available_copies__gt=0
        ).order_by('title')
        self.fields['issue_date'].initial = timezone.localdate()
        self.fields['due_date'].initial = timezone.localdate() + timedelta(days=7)

    def clean(self):
        cleaned = super().clean()
        student = cleaned.get('student')
        issue_date = cleaned.get('issue_date')
        due_date = cleaned.get('due_date')
        if issue_date and due_date and due_date < issue_date:
            self.add_error('due_date', "Due date cannot be before issue date.")
        if student and BookIssue.objects.filter(
            student=student, status=BookIssue.Status.ISSUED
        ).count() >= 2:
            self.add_error('student', "This member already has 2 issued books.")
        return cleaned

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
    condition = forms.ChoiceField(
        choices=[
            ('RETURNED', 'Returned in good condition'),
            ('DAMAGED', 'Returned damaged'),
            ('LOST', 'Book lost'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = BookIssue
        fields = ['return_date', 'condition_notes']
        widgets = {
            'return_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'condition_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def clean_return_date(self):
        return_date = self.cleaned_data.get('return_date')
        if return_date and return_date < self.instance.issue_date:
            raise forms.ValidationError("Return date cannot be before issue date.")
        return return_date


class FinePaymentForm(forms.ModelForm):
    class Meta:
        model = FinePayment
        fields = ['amount', 'status', 'method', 'notes']
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'method': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
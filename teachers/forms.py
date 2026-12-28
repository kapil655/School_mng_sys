from django import forms
from django.conf import settings

from academics.models import ClassSubject
from .models import (Teacher, Grade, Feedback, Homework, Test, TestMark,
                     ExamMarkSubmission, ExamMark)


STUDENT_QS = lambda: settings.AUTH_USER_MODEL and \
    __import__('accounts.models', fromlist=['User']).User.objects.filter(role='STUDENT', is_active=True)


class TeacherProfileForm(forms.ModelForm):
    class Meta:
        model  = Teacher
        fields = ['employee_id', 'qualification', 'joining_date', 'assigned_classes']
        widgets = {
            'employee_id':       forms.TextInput(attrs={'class': 'form-control'}),
            'qualification':     forms.TextInput(attrs={'class': 'form-control'}),
            'joining_date':      forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'assigned_classes':  forms.SelectMultiple(attrs={'class': 'form-select', 'size': 8}),
        }


class GradeForm(forms.ModelForm):
    class Meta:
        model  = Grade
        fields = ['student', 'class_subject', 'term', 'grade', 'remarks']
        widgets = {
            'student':       forms.Select(attrs={'class': 'form-select'}),
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'term':          forms.Select(attrs={'class': 'form-select'}),
            'grade':         forms.TextInput(attrs={'class': 'form-control'}),
            'remarks':       forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class FeedbackForm(forms.ModelForm):
    class Meta:
        model  = Feedback
        fields = ['student', 'class_subject', 'title', 'message', 'is_positive']
        widgets = {
            'student':       forms.Select(attrs={'class': 'form-select'}),
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'title':         forms.TextInput(attrs={'class': 'form-control'}),
            'message':       forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_positive':   forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class HomeworkForm(forms.ModelForm):
    class Meta:
        model  = Homework
        fields = ['class_subject', 'title', 'description', 'assigned_on', 'due_date', 'attachment', 'is_active']
        widgets = {
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'title':         forms.TextInput(attrs={'class': 'form-control'}),
            'description':   forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'assigned_on':   forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'due_date':      forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'attachment':    forms.FileInput(attrs={'class': 'form-control'}),
            'is_active':     forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TestForm(forms.ModelForm):
    class Meta:
        model  = Test
        fields = ['class_subject', 'title', 'date', 'full_marks', 'pass_marks', 'description']
        widgets = {
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'title':         forms.TextInput(attrs={'class': 'form-control'}),
            'date':          forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'full_marks':    forms.NumberInput(attrs={'class': 'form-control'}),
            'pass_marks':    forms.NumberInput(attrs={'class': 'form-control'}),
            'description':   forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


# Admin CRUD uses the combined user/profile form from the account app.
from accounts.forms import TeacherForm


class TestMarkForm(forms.ModelForm):
    class Meta:
        model  = TestMark
        fields = ['student', 'marks', 'remarks']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'marks':   forms.NumberInput(attrs={'class': 'form-control'}),
            'remarks': forms.TextInput(attrs={'class': 'form-control'}),
        }


class ExamSubmissionForm(forms.ModelForm):
    class Meta:
        model  = ExamMarkSubmission
        fields = ['class_subject', 'academic_year', 'exam_name']
        widgets = {
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'exam_name':     forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Mid Term / Final'}),
        }


class ExamMarkForm(forms.ModelForm):
    class Meta:
        model  = ExamMark
        fields = ['marks', 'is_absent']
        widgets = {
            'marks':     forms.NumberInput(attrs={'class': 'form-control'}),
            'is_absent': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


        from academics.models import ClassSubject, AcademicYear  # add if not already imported


class TestForm(forms.ModelForm):
    class Meta:
        model  = Test
        fields = ['class_subject', 'title', 'term', 'date', 'full_marks', 'pass_marks', 'description']
        widgets = {
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'title':         forms.TextInput(attrs={'class': 'form-control'}),
            'term':          forms.Select(attrs={
                                'class': 'form-select',
                                'id': 'id_term',
                             }),
            'date':          forms.DateInput(attrs={
                                'class': 'form-control',
                                'type': 'date',
                                'id': 'id_date',
                             }),
            'full_marks':    forms.NumberInput(attrs={'class': 'form-control'}),
            'pass_marks':    forms.NumberInput(attrs={'class': 'form-control'}),
            'description':   forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }
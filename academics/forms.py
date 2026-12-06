from django import forms
from .models import AcademicYear, Class, Section, Subject, ClassSubject


class AcademicYearForm(forms.ModelForm):
    class Meta:
        model  = AcademicYear
        fields = ['name', 'start_date', 'end_date', 'is_current']
        widgets = {
            'name':       forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-2025'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date':   forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_current': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('start_date'), cleaned.get('end_date')
        if start and end and start >= end:
            raise forms.ValidationError("End date must be after start date.")
        return cleaned


class ClassForm(forms.ModelForm):
    class Meta:
        model  = Class
        fields = ['name', 'code', 'order', 'description']
        widgets = {
            'name':        forms.TextInput(attrs={'class': 'form-control'}),
            'code':        forms.TextInput(attrs={'class': 'form-control'}),
            'order':       forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class SectionForm(forms.ModelForm):
    class Meta:
        model  = Section
        fields = ['name', 'class_obj', 'capacity', 'room_no']
        widgets = {
            'name':      forms.TextInput(attrs={'class': 'form-control'}),
            'class_obj': forms.Select(attrs={'class': 'form-select'}),
            'capacity':  forms.NumberInput(attrs={'class': 'form-control'}),
            'room_no':   forms.TextInput(attrs={'class': 'form-control'}),
        }


class SubjectForm(forms.ModelForm):
    class Meta:
        model  = Subject
        fields = ['name', 'code', 'is_elective', 'description']
        widgets = {
            'name':        forms.TextInput(attrs={'class': 'form-control'}),
            'code':        forms.TextInput(attrs={'class': 'form-control'}),
            'is_elective': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class ClassSubjectForm(forms.ModelForm):
    class Meta:
        model  = ClassSubject
        fields = ['class_obj', 'subject', 'academic_year', 'full_marks', 'pass_marks', 'is_optional']
        widgets = {
            'class_obj':     forms.Select(attrs={'class': 'form-select'}),
            'subject':       forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'full_marks':    forms.NumberInput(attrs={'class': 'form-control'}),
            'pass_marks':    forms.NumberInput(attrs={'class': 'form-control'}),
            'is_optional':   forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
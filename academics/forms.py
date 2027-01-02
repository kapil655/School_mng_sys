from django import forms
from .models import AcademicYear, Class, Grade, Section, Subject, ClassSubject, TeacherAssignment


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
        fields = [
            'name', 'code', 'grades', 'is_elective',
            'is_compulsory', 'stream', 'description',
        ]
        widgets = {
            'name':        forms.TextInput(attrs={'class': 'form-control'}),
            'code':        forms.TextInput(attrs={'class': 'form-control'}),
            'grades':      forms.SelectMultiple(attrs={'class': 'form-select', 'size': 8}),
            'is_elective': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_compulsory': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'stream':      forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('is_elective'):
            grades = cleaned.get('grades')
            if grades and grades.filter(grade_number__lte=8).exists():
                self.add_error(
                    'grades',
                    'Elective subjects can only be assigned to grades 9–12.',
                )
            if cleaned.get('is_compulsory'):
                self.add_error(
                    'is_compulsory',
                    'An elective subject cannot also be compulsory.',
                )
        return cleaned


class GradeCurriculumForm(forms.ModelForm):
    class Meta:
        model = Grade
        fields = ['grade_number', 'sections']
        widgets = {
            'grade_number': forms.NumberInput(attrs={
                'class': 'form-control', 'min': 1, 'max': 12,
            }),
            'sections': forms.SelectMultiple(attrs={'class': 'form-select'}),
        }

    def clean_grade_number(self):
        grade_number = self.cleaned_data['grade_number']
        if not 1 <= grade_number <= 12:
            raise forms.ValidationError('Grade number must be from 1 to 12.')
        return grade_number


class TeacherAssignmentForm(forms.ModelForm):
    class Meta:
        model = TeacherAssignment
        fields = ['teacher', 'grade', 'subject']
        widgets = {
            'teacher': forms.Select(attrs={'class': 'form-select'}),
            'grade': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean(self):
        cleaned = super().clean()
        grade, subject = cleaned.get('grade'), cleaned.get('subject')
        if grade and subject and not subject.grades.filter(pk=grade.pk).exists():
            self.add_error('subject', 'This subject is not offered in the selected grade.')
        return cleaned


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
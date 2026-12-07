from django import forms
from .models import Period, TimetableEntry

class PeriodForm(forms.ModelForm):
    class Meta:
        model = Period
        fields = ['name', 'start_time', 'end_time', 'order']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
        }

class TimetableEntryForm(forms.ModelForm):
    class Meta:
        model = TimetableEntry
        fields = ['academic_year', 'class_obj', 'section', 'day', 'period', 'subject', 'teacher']
        widgets = {f: forms.Select(attrs={'class': 'form-select'}) for f in ['academic_year', 'class_obj', 'section', 'day', 'period', 'subject', 'teacher']}
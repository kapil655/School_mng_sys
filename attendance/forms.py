from django import forms
from django.utils import timezone
from academics.models import Section, AcademicYear
from .models import StudentAttendance, TeacherAttendance


class TakeAttendanceForm(forms.Form):
    """Used by teacher to pick section + date, then submit all rows."""
    section = forms.ModelChoiceField(
        queryset=Section.objects.select_related('class_obj'),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )


class TeacherSelfAttendanceForm(forms.ModelForm):
    class Meta:
        model  = TeacherAttendance
        fields = ['date', 'status', 'remarks']
        widgets = {
            'date':    forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status':  forms.Select(attrs={'class': 'form-select'}),
            'remarks': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.teacher = teacher

    def clean_date(self):
        d = self.cleaned_data['date']
        if d > timezone.localdate():
            raise forms.ValidationError("Cannot mark attendance for a future date.")
        return d

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.teacher:
            instance.teacher = self.teacher
        if commit:
            instance.save()
        return instance
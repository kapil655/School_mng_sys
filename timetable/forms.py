from django import forms
from .models import Period
from academics.models import Class, Grade, Section, Subject, AcademicYear
from teachers.models import Teacher


class PeriodForm(forms.ModelForm):
    period_no = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
    )

    class Meta:
        model = Period
        fields = [
            'name', 'start_time', 'end_time', 'period_no',
            'grade', 'class_obj', 'section', 'subject', 'teacher', 'day',
            'academic_year',
        ]
        widgets = {
            'name':       forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Period 1'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'end_time':   forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'grade':      forms.Select(attrs={'class': 'form-select'}),
            'class_obj':  forms.Select(attrs={'class': 'form-select'}),
            'section':    forms.Select(attrs={'class': 'form-select'}),
            'subject':    forms.Select(attrs={'class': 'form-select'}),
            'teacher':    forms.Select(attrs={'class': 'form-select'}),
            'day':        forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Default to current academic year
        current_year = AcademicYear.get_current()
        if current_year:
            self.fields['academic_year'].initial = current_year
        if self.instance.pk:
            self.initial['period_no'] = self.instance.period_no or self.instance.order

    def save(self, commit=True):
        period = super().save(commit=False)
        period.order = self.cleaned_data['period_no']
        if period.grade_id and not period.class_obj_id:
            period.class_obj = Class.objects.filter(
                order=period.grade.grade_number
            ).first()
        if commit:
            period.save()
            self.save_m2m()
        return period

    def clean(self):
        cleaned = super().clean()
        start_time = cleaned.get('start_time')
        end_time = cleaned.get('end_time')
        if start_time and end_time and start_time >= end_time:
            self.add_error('end_time', 'End time must be after start time.')
        section = cleaned.get('section')
        class_obj = cleaned.get('class_obj')
        if section and class_obj and section.class_obj_id != class_obj.pk:
            self.add_error('section', 'Selected section does not belong to this grade.')
        return cleaned
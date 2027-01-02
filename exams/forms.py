from django import forms
from academics.models import AcademicYear
from .models import ExamSchedule, Marks


class ResultFilterForm(forms.Form):
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    published = forms.ChoiceField(
        choices=[('', 'All'), ('1', 'Published'), ('0', 'Unpublished')],
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )


class RejectForm(forms.Form):
    remarks = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3,
                                     'placeholder': 'Explain why this submission is rejected...'}),
        required=True,
    )


class ExamScheduleForm(forms.ModelForm):
    class Meta:
        model = ExamSchedule
        fields = ['title', 'grade', 'subject', 'exam_date', 'start_time', 'duration', 'max_marks']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'grade': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.Select(attrs={'class': 'form-select'}),
            'exam_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'duration': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'max_marks': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
        }

    def clean_duration(self):
        value = self.cleaned_data['duration']
        if value < 1:
            raise forms.ValidationError('Duration must be at least one minute.')
        return value

    def clean_max_marks(self):
        value = self.cleaned_data['max_marks']
        if value < 1:
            raise forms.ValidationError('Maximum marks must be at least one.')
        return value


class MarksForm(forms.ModelForm):
    class Meta:
        model = Marks
        fields = [
            'student', 'subject', 'exam_name', 'marks_obtained',
            'max_marks', 'is_published',
        ]
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.Select(attrs={'class': 'form-select'}),
            'exam_name': forms.TextInput(attrs={'class': 'form-control'}),
            'marks_obtained': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'step': '0.01'}),
            'max_marks': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'step': '0.01'}),
            'is_published': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned = super().clean()
        obtained, maximum = cleaned.get('marks_obtained'), cleaned.get('max_marks')
        if obtained is not None and obtained < 0:
            self.add_error('marks_obtained', 'Marks cannot be negative.')
        if maximum is not None and maximum <= 0:
            self.add_error('max_marks', 'Maximum marks must be greater than zero.')
        if obtained is not None and maximum is not None and obtained > maximum:
            self.add_error('marks_obtained', 'Marks cannot exceed the maximum.')
        return cleaned
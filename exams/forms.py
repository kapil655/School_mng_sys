from django import forms
from academics.models import AcademicYear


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
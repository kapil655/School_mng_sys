from django import forms
from .models import Student


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model  = Student
        fields = ['guardian_name', 'guardian_phone']
        widgets = {
            'guardian_name':  forms.TextInput(attrs={'class': 'form-control'}),
            'guardian_phone': forms.TextInput(attrs={'class': 'form-control'}),
        }


# Admin CRUD uses the combined user/profile form from the account app.
from accounts.forms import StudentForm
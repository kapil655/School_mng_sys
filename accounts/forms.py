from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from .models import User, Profile
from academics.models import Class, Subject

class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@school.com'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••'})
    )

class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(label='Password', widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    password2 = forms.CharField(label='Confirm Password', widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    
    class_obj = forms.ModelChoiceField(
        queryset=Class.objects.all().order_by('order', 'name'),
        required=False, 
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_class_obj'}),
        label="Select Class",
        empty_label="— Select a Class —"
    )

    # NEW: Elective Subject for Class 9 & 10
    elective_subject = forms.ModelChoiceField(
        queryset=Subject.objects.filter(code__in=['OMATH01', 'ECO01']), # Only Optional Math and Economics
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_elective_subject'}),
        label="Elective Subject (Class 9 & 10 Only)",
        empty_label="— Select an Elective —"
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'role']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control'}),
            'email':      forms.EmailInput(attrs={'class': 'form-control'}),
            'phone':      forms.TextInput(attrs={'class': 'form-control'}),
            'role':       forms.Select(attrs={'class': 'form-select', 'id': 'id_role'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get('role')
        class_obj = cleaned_data.get('class_obj')
        elective = cleaned_data.get('elective_subject')

        if role == 'STUDENT':
            if not class_obj:
                self.add_error('class_obj', "Please select a class.")
            elif class_obj.order >= 9 and not elective:
                self.add_error('elective_subject', "You must choose an elective for Class 9 or 10.")
        
        return cleaned_data

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Passwords do not match.")
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        
        # Store selected data temporarily to pass to signals
        user._selected_class = self.cleaned_data.get('class_obj') 
        user._selected_elective = self.cleaned_data.get('elective_subject')
        
        if commit:
            user.save()
        return user

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['bio', 'address', 'dob', 'gender']
        widgets = {
            'bio':     forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
            'dob':     forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'gender':  forms.Select(attrs={'class': 'form-select'}),
        }

class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'phone', 'avatar']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control'}),
            'phone':      forms.TextInput(attrs={'class': 'form-control'}),
            'avatar':     forms.FileInput(attrs={'class': 'form-control'}),
        }
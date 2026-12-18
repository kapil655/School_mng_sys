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
    password1 = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    password2 = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )

    # For students
    class_obj = forms.ModelChoiceField(
        queryset=Class.objects.all().order_by('order', 'name'),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_class_obj'}),
        label="Select Class (Students Only)",
        empty_label="— Select a Class —"
    )
    elective_subject = forms.ModelChoiceField(
        queryset=Subject.objects.filter(code__in=['OMATH01', 'ECO01']),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_elective_subject'}),
        label="Elective Subject (Class 9 & 10 Only)",
        empty_label="— Select an Elective —"
    )

    # For parents — select their child
    child = forms.ModelChoiceField(
        queryset=User.objects.filter(role='STUDENT', is_active=True).order_by('first_name'),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_child'}),
        label="Select Your Child (Parents Only)",
        empty_label="— Select Your Child —"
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # 🚨 If any admin already exists, remove Admin options from the dropdown
        admin_exists = (
            User.objects.filter(role__in=['SUPER_ADMIN', 'ADMIN']).exists()
            or User.objects.filter(is_superuser=True).exists()
        )
        if admin_exists:
            self.fields['role'].choices = [
                (value, label) for value, label in User.Role.choices
                if value not in ('SUPER_ADMIN', 'ADMIN')
            ]

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("❌ An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get('role')
        class_obj = cleaned.get('class_obj')
        elective = cleaned.get('elective_subject')
        child = cleaned.get('child')

        # Server-side block: no second admin
        if role in ('SUPER_ADMIN', 'ADMIN'):
            admin_exists = (
                User.objects.filter(role__in=['SUPER_ADMIN', 'ADMIN']).exists()
                or User.objects.filter(is_superuser=True).exists()
            )
            if admin_exists:
                raise forms.ValidationError(
                    "An admin already exists. You cannot register another admin."
                )

        if role == 'STUDENT':
            if not class_obj:
                self.add_error('class_obj', "Please select a class.")
            elif class_obj.order >= 9 and not elective:
                self.add_error('elective_subject', "You must choose an elective for Class 9 or 10.")

        elif role == 'PARENT':
            if not child:
                self.add_error('child', "Please select your child.")

        return cleaned

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Passwords do not match.")
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        user._selected_class = self.cleaned_data.get('class_obj')
        user._selected_elective = self.cleaned_data.get('elective_subject')
        user._selected_child = self.cleaned_data.get('child')  # pass to signal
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
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from .models import User, Profile
from academics.models import Class, Subject, ClassSubject, AcademicYear


def get_teacher_class_subjects():
    current_year = AcademicYear.get_current()
    mappings = ClassSubject.objects.select_related(
        'class_obj', 'subject', 'academic_year'
    ).prefetch_related('teachers').order_by(
        'class_obj_id', 'subject_id', '-academic_year__start_date'
    )

    selected = {}
    for mapping in mappings:
        key = (mapping.class_obj_id, mapping.subject_id)
        if (
            key not in selected
            or (
                current_year
                and mapping.academic_year_id == current_year.pk
            )
        ):
            selected[key] = mapping

    return list(selected.values())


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

    # ===== STUDENT FIELDS =====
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

    # ===== PARENT FIELD =====
    child = forms.ModelChoiceField(
        queryset=User.objects.filter(role='STUDENT', is_active=True).order_by('first_name'),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_child'}),
        label="Select Your Child (Parents Only)",
        empty_label="— Select Your Child —"
    )

    # ===== TEACHER FIELDS =====
    teacher_class = forms.ModelChoiceField(
        queryset=Class.objects.all().order_by('order', 'name'),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_teacher_class'}),
        label="Select Class (Teachers Only)",
        empty_label="— Select a Class —"
    )
    teacher_subject = forms.ModelChoiceField(
        queryset=ClassSubject.objects.none(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'id_teacher_subject'}),
        label="Select Subject (Teachers Only)",
        empty_label="— Select a Subject —"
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

        # Hide admin options if any admin already exists
        admin_exists = (
            User.objects.filter(role__in=['SUPER_ADMIN', 'ADMIN']).exists()
            or User.objects.filter(is_superuser=True).exists()
        )
        if admin_exists:
            self.fields['role'].choices = [
                (v, l) for v, l in User.Role.choices
                if v not in ('SUPER_ADMIN', 'ADMIN')
            ]

        # Populate teacher_subject queryset based on POST data (if any)
        cs_qs = ClassSubject.objects.filter(
            pk__in=[mapping.pk for mapping in get_teacher_class_subjects()]
        ).select_related(
            'class_obj', 'subject'
        ).order_by('class_obj__order', 'subject__name')

        # If posting with a teacher_class, filter by that
        teacher_class_id = None
        if self.data.get('teacher_class'):
            try:
                teacher_class_id = int(self.data.get('teacher_class'))
            except (ValueError, TypeError):
                pass

        if teacher_class_id:
            cs_qs = cs_qs.filter(class_obj_id=teacher_class_id)

        self.fields['teacher_subject'].queryset = cs_qs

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
        teacher_class = cleaned.get('teacher_class')
        teacher_subject = cleaned.get('teacher_subject')

        # Admin role block
        if role in ('SUPER_ADMIN', 'ADMIN'):
            admin_exists = (
                User.objects.filter(role__in=['SUPER_ADMIN', 'ADMIN']).exists()
                or User.objects.filter(is_superuser=True).exists()
            )
            if admin_exists:
                raise forms.ValidationError(
                    "An admin already exists. You cannot register another admin."
                )

        # Student validation
        if role == 'STUDENT':
            if not class_obj:
                self.add_error('class_obj', "Please select a class.")
            elif class_obj.order >= 9 and not elective:
                self.add_error('elective_subject', "You must choose an elective for Class 9 or 10.")

        # Parent validation
        elif role == 'PARENT':
            if not child:
                self.add_error('child', "Please select your child.")

        # Teacher validation
        elif role == 'TEACHER':
            if not teacher_class:
                self.add_error('teacher_class', "Please select a class to teach.")
            if not teacher_subject:
                self.add_error('teacher_subject', "Please select a subject.")
            if teacher_class and teacher_subject:
                if teacher_subject.class_obj_id != teacher_class.id:
                    self.add_error('teacher_subject', "Subject does not belong to selected class.")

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
        user._selected_child = self.cleaned_data.get('child')
        user._teacher_class = self.cleaned_data.get('teacher_class')
        user._teacher_subject = self.cleaned_data.get('teacher_subject')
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
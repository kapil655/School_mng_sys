from django import forms
from accounts.models import User
from academics.models import AcademicYear, Grade, Section
from .models import Student


class StudentAdminForm(forms.ModelForm):
    first_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    phone = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    password = forms.CharField(required=False, widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    is_active = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))

    class Meta:
        model = Student
        fields = [
            'grade', 'section', 'academic_year', 'roll_number',
            'admission_date', 'guardian_name', 'guardian_phone',
        ]
        widgets = {
            'grade': forms.Select(attrs={'class': 'form-select'}),
            'section': forms.Select(attrs={'class': 'form-select'}),
            'academic_year': forms.Select(attrs={'class': 'form-select'}),
            'roll_number': forms.TextInput(attrs={'class': 'form-control'}),
            'admission_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'guardian_name': forms.TextInput(attrs={'class': 'form-control'}),
            'guardian_phone': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['grade'].queryset = Grade.objects.all()
        self.fields['section'].queryset = Section.objects.select_related('class_obj')
        self.fields['academic_year'].queryset = AcademicYear.objects.all()
        if self.instance.pk:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
            self.fields['phone'].initial = self.instance.user.phone
            self.fields['is_active'].initial = self.instance.user.is_active
        else:
            self.fields['password'].required = True

    def clean_email(self):
        email = self.cleaned_data['email']
        users = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            users = users.exclude(pk=self.instance.user_id)
        if users.exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        grade, section = cleaned.get('grade'), cleaned.get('section')
        if grade and section and section.class_obj.order != grade.grade_number:
            self.add_error('section', 'Section must belong to the selected grade.')
        return cleaned

    def save(self, commit=True):
        from accounts.models import Profile, User
        student = super().save(commit=False)
        data = self.cleaned_data
        if student.pk:
            user = student.user
            user.first_name = data['first_name']
            user.last_name = data['last_name']
            user.email = data['email']
            user.phone = data['phone']
            user.is_active = data['is_active']
            if data.get('password'):
                user.set_password(data['password'])
        else:
            user = User.objects.create_user(
                email=data['email'],
                password=data['password'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                phone=data['phone'],
                role=User.Role.STUDENT,
                is_active=data['is_active'],
            )
            student = Student.objects.get(user=user)
        if commit:
            user.save()
            student.user = user
            student.save()
            Profile.objects.get_or_create(user=user)
        return student


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model  = Student
        fields = ['guardian_name', 'guardian_phone']
        widgets = {
            'guardian_name':  forms.TextInput(attrs={'class': 'form-control'}),
            'guardian_phone': forms.TextInput(attrs={'class': 'form-control'}),
        }
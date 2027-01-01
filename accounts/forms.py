from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.utils import timezone

from academics.models import AcademicYear, Class, Subject, ClassSubject, Section
from exams.models import ExamSchedule, Result
from notices.models import Notice, SchoolEvent
from students.models import Student
from teachers.models import Homework, Teacher, Test
from .models import User, Profile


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


class TeacherForm(forms.ModelForm):
    first_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(label='Username / Email', widget=forms.EmailInput(attrs={'class': 'form-control'}))
    phone = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text='Leave blank to keep the existing password.',
    )
    employee_id = forms.CharField(max_length=30, widget=forms.TextInput(attrs={'class': 'form-control'}))
    qualification = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    joining_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )
    assigned_classes = forms.ModelMultipleChoiceField(
        queryset=ClassSubject.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': 8}),
    )

    class Meta:
        model = Teacher
        fields = [
            'employee_id', 'qualification', 'joining_date',
            'assigned_classes',
        ]

    def __init__(self, *args, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        if instance and instance.pk:
            self.fields['password'].help_text = 'Leave blank to keep the existing password.'
            self.fields['first_name'].initial = instance.user.first_name
            self.fields['last_name'].initial = instance.user.last_name
            self.fields['email'].initial = instance.user.email
            self.fields['phone'].initial = instance.user.phone

    def clean_email(self):
        email = self.cleaned_data['email']
        queryset = User.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.user_id)
        if queryset.exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email

    def clean_employee_id(self):
        employee_id = self.cleaned_data['employee_id']
        queryset = Teacher.objects.filter(employee_id__iexact=employee_id)
        if self.instance and self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError('A teacher with this employee ID already exists.')
        return employee_id

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and not cleaned.get('password'):
            self.add_error('password', 'A password is required when adding a teacher.')
        return cleaned

    def save(self, commit=True):
        data = self.cleaned_data
        with transaction.atomic():
            teacher = super().save(commit=False)
            if teacher.pk:
                user = teacher.user
                user.first_name = data['first_name']
                user.last_name = data['last_name']
                user.email = data['email']
                user.phone = data['phone']
                if data.get('password'):
                    user.set_password(data['password'])
                user.save()
            else:
                user = User.objects.create_user(
                    email=data['email'],
                    password=data['password'],
                    first_name=data['first_name'],
                    last_name=data['last_name'],
                    phone=data['phone'],
                    role=User.Role.TEACHER,
                )
                teacher = Teacher.objects.get(user=user)

            teacher.employee_id = data['employee_id']
            teacher.qualification = data['qualification']
            teacher.joining_date = data['joining_date'] or timezone.localdate()
            if commit:
                teacher.save()
                teacher.assigned_classes.set(data['assigned_classes'])
            Profile.objects.get_or_create(user=user)
        return teacher


class StudentForm(forms.ModelForm):
    first_name = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=50, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(label='Username / Email', widget=forms.EmailInput(attrs={'class': 'form-control'}))
    phone = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text='Leave blank to keep the existing password.',
    )
    section = forms.ModelChoiceField(
        queryset=Section.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    roll_number = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    admission_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
    guardian_name = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    guardian_phone = forms.CharField(max_length=15, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    is_active = forms.BooleanField(required=False, initial=True, widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))

    class Meta:
        model = Student
        fields = [
            'section', 'academic_year', 'roll_number', 'admission_date',
            'guardian_name', 'guardian_phone',
        ]

    def __init__(self, *args, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['section'].queryset = Section.objects.select_related(
            'class_obj'
        ).all()
        if instance and instance.pk:
            self.fields['first_name'].initial = instance.user.first_name
            self.fields['last_name'].initial = instance.user.last_name
            self.fields['email'].initial = instance.user.email
            self.fields['phone'].initial = instance.user.phone
            self.fields['is_active'].initial = instance.user.is_active

    def clean_email(self):
        email = self.cleaned_data['email']
        queryset = User.objects.filter(email__iexact=email)
        if self.instance and self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.user_id)
        if queryset.exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email

    def clean_roll_number(self):
        roll_number = self.cleaned_data.get('roll_number', '').strip()
        if not roll_number:
            return ''
        queryset = Student.objects.filter(roll_number__iexact=roll_number)
        if self.instance and self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError('A student with this roll number already exists.')
        return roll_number

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and not cleaned.get('password'):
            self.add_error('password', 'A password is required when adding a student.')
        return cleaned

    def save(self, commit=True):
        data = self.cleaned_data
        with transaction.atomic():
            student = super().save(commit=False)
            if student.pk:
                user = student.user
                user.first_name = data['first_name']
                user.last_name = data['last_name']
                user.email = data['email']
                user.phone = data['phone']
                user.is_active = data['is_active']
                if data.get('password'):
                    user.set_password(data['password'])
                user.save()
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

            student.section = data['section']
            student.academic_year = data['academic_year']
            student.roll_number = data['roll_number'] or student.roll_number
            student.admission_date = data['admission_date']
            student.guardian_name = data['guardian_name']
            student.guardian_phone = data['guardian_phone']
            if commit:
                student.save()
            Profile.objects.get_or_create(user=user)
        return student


class GradeForm(forms.ModelForm):
    class Meta:
        model = Class
        fields = ['name', 'code', 'order', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class HomeworkForm(forms.ModelForm):
    class Meta:
        model = Homework
        fields = [
            'class_subject', 'teacher', 'title', 'description',
            'assigned_on', 'due_date', 'attachment', 'is_active',
        ]
        widgets = {
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'teacher': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'assigned_on': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'attachment': forms.FileInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TestForm(forms.ModelForm):
    class Meta:
        model = Test
        fields = [
            'class_subject', 'teacher', 'title', 'term', 'date',
            'full_marks', 'pass_marks', 'description',
        ]
        widgets = {
            'class_subject': forms.Select(attrs={'class': 'form-select'}),
            'teacher': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'term': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'full_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'pass_marks': forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class MarksForm(forms.ModelForm):
    class Meta:
        model = Result
        fields = ['student', 'submission', 'obtained_marks', 'total_marks']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'submission': forms.Select(attrs={'class': 'form-select'}),
            'obtained_marks': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'step': '0.01'}),
            'total_marks': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'step': '0.01'}),
        }

    def clean(self):
        cleaned = super().clean()
        obtained = cleaned.get('obtained_marks')
        total = cleaned.get('total_marks')
        if total is not None and total <= 0:
            self.add_error('total_marks', 'Maximum marks must be greater than zero.')
        if obtained is not None and obtained < 0:
            self.add_error('obtained_marks', 'Obtained marks cannot be negative.')
        if obtained is not None and total is not None and obtained > total:
            self.add_error('obtained_marks', 'Obtained marks cannot exceed maximum marks.')
        return cleaned

    def save(self, commit=True):
        result = super().save(commit=False)
        total = result.total_marks
        result.percentage = result.obtained_marks / total * 100 if total else 0
        result.grade = _grade_from_percentage(result.percentage)
        result.is_pass = result.obtained_marks >= result.submission.class_subject.pass_marks
        if commit:
            result.save()
        return result


def _grade_from_percentage(percentage):
    if percentage >= 90:
        return 'A+'
    if percentage >= 80:
        return 'A'
    if percentage >= 70:
        return 'B+'
    if percentage >= 60:
        return 'B'
    if percentage >= 50:
        return 'C'
    if percentage >= 40:
        return 'D'
    return 'F'


class NoticeForm(forms.ModelForm):
    expires_at = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(
            attrs={'class': 'form-control', 'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
        input_formats=['%Y-%m-%dT%H:%M'],
    )

    class Meta:
        model = Notice
        fields = [
            'title', 'content', 'audience', 'target_grade',
            'expires_at', 'is_active', 'is_pinned',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'audience': forms.Select(attrs={'class': 'form-select'}),
            'target_grade': forms.Select(attrs={'class': 'form-select'}),
            'expires_at': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_pinned': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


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
            'duration': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'max_marks': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
        }

    def clean_duration(self):
        duration = self.cleaned_data['duration']
        if duration < 1:
            raise forms.ValidationError('Duration must be at least one minute.')
        return duration

    def clean_max_marks(self):
        max_marks = self.cleaned_data['max_marks']
        if max_marks < 1:
            raise forms.ValidationError('Maximum marks must be at least one.')
        return max_marks


class SchoolEventForm(forms.ModelForm):
    class Meta:
        model = SchoolEvent
        fields = ['title', 'description', 'event_date', 'event_type']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'event_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'event_type': forms.Select(attrs={'class': 'form-select'}),
        }
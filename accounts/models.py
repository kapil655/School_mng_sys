from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        SUPER_ADMIN = 'SUPER_ADMIN', 'Super Admin'
        ADMIN       = 'ADMIN',       'Admin'
        PRINCIPAL   = 'PRINCIPAL',   'Principal'
        TEACHER     = 'TEACHER',     'Teacher'
        STUDENT     = 'STUDENT',     'Student'
        PARENT      = 'PARENT',      'Parent'
        ACCOUNTANT  = 'ACCOUNTANT',  'Accountant'
        LIBRARIAN   = 'LIBRARIAN',   'Librarian'

    email      = models.EmailField(unique=True)
    first_name = models.CharField(max_length=50)
    last_name  = models.CharField(max_length=50, blank=True)
    phone      = models.CharField(max_length=15, blank=True)
    role       = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    avatar     = models.ImageField(upload_to='avatars/', null=True, blank=True)

    is_active  = models.BooleanField(default=True)
    is_staff   = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD  = 'email'
    REQUIRED_FIELDS = ['first_name', 'role']

    class Meta:
        db_table = 'accounts_user'
        ordering = ['-date_joined']

    def __str__(self):
        return f"{self.get_full_name()} ({self.email})"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name

    # Role helpers
    @property
    def is_super_admin(self): return self.role == self.Role.SUPER_ADMIN
    @property
    def is_admin(self):       return self.role in (self.Role.SUPER_ADMIN, self.Role.ADMIN)
    @property
    def is_teacher(self):     return self.role == self.Role.TEACHER
    @property
    def is_student(self):     return self.role == self.Role.STUDENT
    @property
    def is_parent(self):      return self.role == self.Role.PARENT


class Profile(models.Model):
    user       = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    bio        = models.TextField(blank=True)
    address    = models.CharField(max_length=255, blank=True)
    dob        = models.DateField(null=True, blank=True)
    gender     = models.CharField(max_length=10, choices=[('M','Male'),('F','Female'),('O','Other')], blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile: {self.user.email}"


class ParentProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='parent_profile',
        limit_choices_to={'role': 'PARENT'},
    )
    children = models.ManyToManyField(
        'students.Student',
        blank=True,
        related_name='parents',
    )
    relation = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Parent: {self.user.get_full_name()}"
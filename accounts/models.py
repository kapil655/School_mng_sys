from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.utils import timezone
from .managers import UserManager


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
    is_blocked = models.BooleanField(default=False)
    blocked_until = models.DateTimeField(null=True, blank=True)
    block_reason = models.TextField(blank=True)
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

    def is_currently_blocked(self):
        if not self.is_blocked:
            return False
        if self.blocked_until is None:
            return True
        return self.blocked_until > timezone.now()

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
    
    # 🚨 NEW: For Parents, link to their child
    child      = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='parent_of',
                                   limit_choices_to={'role': 'STUDENT'},
                                   help_text="Parent's child (Student)")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile: {self.user.email}"
from django.contrib import admin
from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display  = ('roll_number', 'user', 'section', 'academic_year', 'guardian_name')
    list_filter   = ('section__class_obj', 'academic_year')
    search_fields = ('roll_number', 'user__email', 'user__first_name', 'user__last_name')
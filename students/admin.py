from django.contrib import admin
from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    change_list_template = 'admin/students/student/change_list.html'
    change_form_template = 'admin/students/student/change_form.html'
    list_display  = ('roll_number', 'user', 'section', 'academic_year', 'guardian_name')
    list_filter   = ('section__class_obj', 'academic_year')
    search_fields = ('roll_number', 'user__email', 'user__first_name', 'user__last_name')
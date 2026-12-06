from django.contrib import admin
from .models import StudentAttendance, TeacherAttendance


@admin.register(StudentAttendance)
class StudentAttendanceAdmin(admin.ModelAdmin):
    list_display  = ('student', 'date', 'section', 'status', 'marked_by')
    list_filter   = ('status', 'date', 'section__class_obj', 'academic_year')
    search_fields = ('student__email', 'student__first_name', 'student__last_name')
    date_hierarchy = 'date'


@admin.register(TeacherAttendance)
class TeacherAttendanceAdmin(admin.ModelAdmin):
    list_display  = ('teacher', 'date', 'status')
    list_filter   = ('status', 'date')
    search_fields = ('teacher__user__email', 'teacher__employee_id')
    date_hierarchy = 'date'
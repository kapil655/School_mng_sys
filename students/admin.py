from django.contrib import admin
from django.db import transaction
from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    change_list_template = 'admin/students/student/change_list.html'
    change_form_template = 'admin/students/student/change_form.html'
    list_display  = ('roll_number', 'user', 'section', 'academic_year', 'guardian_name')
    list_filter   = ('section__class_obj', 'academic_year')
    search_fields = ('roll_number', 'user__email', 'user__first_name', 'user__last_name')

    def _deactivate_student_user(self, student):
        user = student.user
        if user.is_active:
            user.is_active = False
            user.save(update_fields=['is_active'])

    def delete_model(self, request, obj):
        with transaction.atomic():
            self._deactivate_student_user(obj)
            super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        with transaction.atomic():
            for student in queryset.select_related('user'):
                self._deactivate_student_user(student)
            super().delete_queryset(request, queryset)

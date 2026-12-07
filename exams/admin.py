from django.contrib import admin
from .models import Result


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display  = ('student', 'submission', 'obtained_marks', 'total_marks',
                     'percentage', 'grade', 'is_pass', 'is_published')
    list_filter   = ('is_published', 'is_pass', 'academic_year')
    search_fields = ('student__email', 'student__first_name', 'student__last_name')
    date_hierarchy = 'created_at'
    readonly_fields = ('percentage', 'grade', 'is_pass', 'published_at')
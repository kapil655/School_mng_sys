from django.contrib import admin
from .models import AcademicYear, Class, Section, Subject, ClassSubject


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display  = ('name', 'start_date', 'end_date', 'is_current')
    list_filter   = ('is_current',)
    search_fields = ('name',)


class SectionInline(admin.TabularInline):
    model = Section
    extra = 1


@admin.register(Class)
class ClassAdmin(admin.ModelAdmin):
    list_display  = ('name', 'code', 'order')
    search_fields = ('name', 'code')
    inlines = [SectionInline]


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display  = ('name', 'class_obj', 'capacity', 'room_no')
    list_filter   = ('class_obj',)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display  = ('name', 'code', 'is_elective')
    list_filter   = ('is_elective',)
    search_fields = ('name', 'code')


@admin.register(ClassSubject)
class ClassSubjectAdmin(admin.ModelAdmin):
    list_display  = ('class_obj', 'subject', 'academic_year', 'full_marks', 'pass_marks', 'is_optional')
    list_filter   = ('academic_year', 'class_obj', 'is_optional')
    search_fields = ('class_obj__name', 'subject__name')
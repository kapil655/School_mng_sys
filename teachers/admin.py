from django.contrib import admin
from .models import Teacher, Grade, Feedback, Homework, Test, TestMark, ExamMarkSubmission, ExamMark


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    change_list_template = 'admin/teachers/teacher/change_list.html'
    list_display = ('employee_id', 'user', 'qualification', 'joining_date')
    search_fields = ('employee_id', 'user__email', 'user__first_name')
    filter_horizontal = ('assigned_classes',)


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    change_list_template = 'admin/teachers/grade/change_list.html'
    list_display = ('student', 'class_subject', 'term', 'grade', 'created_by')
    list_filter  = ('term', 'class_subject__class_obj')


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'teacher', 'is_positive', 'created_at')
    list_filter  = ('is_positive',)


@admin.register(Homework)
class HomeworkAdmin(admin.ModelAdmin):
    change_list_template = 'admin/teachers/homework/change_list.html'
    list_display = ('title', 'class_subject', 'teacher', 'due_date', 'is_active')
    list_filter  = ('is_active',)


@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    change_list_template = 'admin/teachers/test/change_list.html'
    list_display = ('title', 'class_subject', 'date', 'full_marks', 'pass_marks')


@admin.register(TestMark)
class TestMarkAdmin(admin.ModelAdmin):
    list_display = ('test', 'student', 'marks')


@admin.register(ExamMarkSubmission)
class ExamMarkSubmissionAdmin(admin.ModelAdmin):
    list_display = ('exam_name', 'class_subject', 'academic_year', 'status', 'submitted_at')
    list_filter  = ('status', 'academic_year')


@admin.register(ExamMark)
class ExamMarkAdmin(admin.ModelAdmin):
    list_display = ('submission', 'student', 'marks', 'is_absent')
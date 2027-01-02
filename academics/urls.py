from django.urls import path
from . import views

app_name = 'academics'

urlpatterns = [
    path('', views.AcademicsDashboardView.as_view(), name='dashboard'),

    # Years
    path('years/',                 views.AcademicYearListView.as_view(),   name='academic_year_list'),
    path('years/add/',             views.AcademicYearCreateView.as_view(), name='academic_year_add'),
    path('years/<int:pk>/edit/',   views.AcademicYearUpdateView.as_view(), name='academic_year_edit'),
    path('years/<int:pk>/delete/', views.AcademicYearDeleteView.as_view(), name='academic_year_delete'),
    path('teacher-assignments/', views.TeacherAssignmentView.as_view(), name='teacher_assignments'),
    path('grade-teacher-assignments/', views.GradeTeacherAssignmentListView.as_view(), name='grade_teacher_assignment_list'),
    path('grade-teacher-assignments/add/', views.GradeTeacherAssignmentCreateView.as_view(), name='grade_teacher_assignment_add'),
    path('grade-teacher-assignments/<int:pk>/edit/', views.GradeTeacherAssignmentUpdateView.as_view(), name='grade_teacher_assignment_edit'),
    path('grade-teacher-assignments/<int:pk>/delete/', views.GradeTeacherAssignmentDeleteView.as_view(), name='grade_teacher_assignment_delete'),

    # Classes
    path('classes/',                 views.ClassListView.as_view(),   name='class_list'),
    path('classes/add/',             views.ClassCreateView.as_view(), name='class_add'),
    path('classes/<int:pk>/edit/',   views.ClassUpdateView.as_view(), name='class_edit'),
    path('classes/<int:pk>/delete/', views.ClassDeleteView.as_view(), name='class_delete'),

    # Sections
    path('sections/',                 views.SectionListView.as_view(),   name='section_list'),
    path('sections/add/',             views.SectionCreateView.as_view(), name='section_add'),
    path('sections/<int:pk>/edit/',   views.SectionUpdateView.as_view(), name='section_edit'),
    path('sections/<int:pk>/delete/', views.SectionDeleteView.as_view(), name='section_delete'),

    # Subjects
    path('subjects/',                 views.SubjectListView.as_view(),   name='subject_list'),
    path('subjects/add/',             views.SubjectCreateView.as_view(), name='subject_add'),
    path('subjects/<int:pk>/edit/',   views.SubjectUpdateView.as_view(), name='subject_edit'),
    path('subjects/<int:pk>/delete/', views.SubjectDeleteView.as_view(), name='subject_delete'),

    # ClassSubjects
    path('class-subjects/',                 views.ClassSubjectListView.as_view(),   name='class_subject_list'),
    path('class-subjects/add/',             views.ClassSubjectCreateView.as_view(), name='class_subject_add'),
    path('class-subjects/<int:pk>/edit/',   views.ClassSubjectUpdateView.as_view(), name='class_subject_edit'),
    path('class-subjects/<int:pk>/delete/', views.ClassSubjectDeleteView.as_view(), name='class_subject_delete'),
]
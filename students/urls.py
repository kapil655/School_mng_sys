from django.urls import path
from . import views

app_name = 'students'

urlpatterns = [
    path('',                         views.DashboardView.as_view(),       name='dashboard'),
    path('admin/students/',          views.AdminStudentListView.as_view(), name='admin_student_list'),

    path('profile/',                 views.ProfileView.as_view(),         name='profile'),
    path('profile/edit/',            views.ProfileUpdateView.as_view(),   name='profile_edit'),

    path('my-class/',                views.MyClassView.as_view(),         name='my_class'),
    path('my-subjects/',             views.MySubjectsView.as_view(),      name='my_subjects'),
    path('subjects/',                views.StudentSubjectsView.as_view(), name='student_subjects'),
    path('teachers/',                views.StudentTeachersView.as_view(), name='student_teachers'),
    path('classmates/',              views.StudentClassmatesView.as_view(), name='student_classmates'),

    path('grades/',                  views.MyGradesView.as_view(),        name='grades'),
    path('feedback/',                views.MyFeedbackView.as_view(),      name='feedback'),

    path('homework/',                views.MyHomeworkView.as_view(),      name='homework_list'),
    path('homework/<int:pk>/',       views.HomeworkDetailView.as_view(),  name='homework_detail'),

    path('tests/',                   views.MyTestsView.as_view(),         name='test_list'),
    path('test-marks/',              views.MyTestMarksView.as_view(),     name='test_marks'),

    path('exam-marks/',              views.MyExamMarksView.as_view(),     name='exam_marks'),
]
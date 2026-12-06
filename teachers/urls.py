from django.urls import path
from . import views

app_name = 'teachers'

urlpatterns = [
    path('',                                         views.DashboardView.as_view(),             name='dashboard'),

    path('students/',                                views.StudentListView.as_view(),           name='student_list'),
    path('classes/',                                 views.MyClassListView.as_view(),           name='class_list'),

    # Grades
    path('grades/',                                  views.GradeListView.as_view(),             name='grade_list'),
    path('grades/add/',                              views.GradeCreateView.as_view(),           name='grade_add'),
    path('grades/<int:pk>/edit/',                    views.GradeUpdateView.as_view(),           name='grade_edit'),
    path('grades/<int:pk>/delete/',                  views.GradeDeleteView.as_view(),           name='grade_delete'),

    # Feedback
    path('feedback/',                                views.FeedbackListView.as_view(),          name='feedback_list'),
    path('feedback/add/',                            views.FeedbackCreateView.as_view(),        name='feedback_add'),
    path('feedback/<int:pk>/delete/',                views.FeedbackDeleteView.as_view(),        name='feedback_delete'),

    # Homework
    path('homework/',                                views.HomeworkListView.as_view(),          name='homework_list'),
    path('homework/add/',                            views.HomeworkCreateView.as_view(),        name='homework_add'),
    path('homework/<int:pk>/edit/',                  views.HomeworkUpdateView.as_view(),        name='homework_edit'),
    path('homework/<int:pk>/delete/',                views.HomeworkDeleteView.as_view(),        name='homework_delete'),

    # Tests
    path('tests/',                                   views.TestListView.as_view(),              name='test_list'),
    path('tests/add/',                               views.TestCreateView.as_view(),            name='test_add'),
    path('tests/<int:pk>/edit/',                     views.TestUpdateView.as_view(),            name='test_edit'),
    path('tests/<int:pk>/delete/',                   views.TestDeleteView.as_view(),            name='test_delete'),

    # Test Marks
    path('test-marks/',                              views.TestMarkListView.as_view(),          name='test_mark_list'),
    path('tests/<int:test_pk>/marks/add/',           views.TestMarkCreateView.as_view(),        name='test_mark_add'),

    # Exam submissions → admin
    path('exam-submissions/',                        views.ExamSubmissionListView.as_view(),    name='exam_mark_list'),
    path('exam-submissions/add/',                    views.ExamSubmissionCreateView.as_view(),  name='exam_mark_add'),
    path('exam-submissions/<int:pk>/',               views.ExamSubmissionDetailView.as_view(),  name='exam_mark_submit'),
]
from django.urls import path
from . import views

app_name = 'exams'

urlpatterns = [
    # Admin
    path('',                                    views.AdminDashboardView.as_view(),     name='admin_dashboard'),
    path('submissions/',                        views.SubmissionListView.as_view(),     name='submission_list'),
    path('submissions/<int:pk>/',               views.SubmissionDetailView.as_view(),   name='submission_detail'),
    path('submissions/<int:pk>/approve/',       views.ApproveSubmissionView.as_view(),  name='approve'),
    path('submissions/<int:pk>/reject/',        views.RejectSubmissionView.as_view(),   name='reject'),
    path('submissions/<int:pk>/publish/',       views.PublishResultsView.as_view(),     name='publish'),

    path('results/',                            views.ResultListView.as_view(),         name='result_list'),
    path('results/<int:pk>/',                   views.ResultDetailView.as_view(),       name='result_detail'),

    # Teacher
    path('my-submissions/',                     views.TeacherSubmissionListView.as_view(), name='teacher_submissions'),

    # Student
    path('my-results/',                         views.StudentResultsView.as_view(),     name='student_results'),
    path('my-report-card/',                     views.StudentReportCardView.as_view(),  name='student_report_card'),
]
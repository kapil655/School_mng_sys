from django.urls import path

from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.report_dashboard, name='dashboard'),
    path('attendance/csv/', views.attendance_csv, name='attendance_csv'),
    path('fees/csv/', views.fee_collection_csv, name='fees_csv'),
    path('results/csv/', views.results_csv, name='results_csv'),
    path('student/<int:student_id>/report-card/', views.student_report_card, name='student_report_card'),
]

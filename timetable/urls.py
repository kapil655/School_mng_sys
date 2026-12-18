from django.urls import path
from . import views

app_name = 'timetable'

urlpatterns = [
    path('periods/', views.PeriodListView.as_view(), name='period_list'),
    path('periods/add/', views.PeriodCreateView.as_view(), name='period_add'),
    path('periods/<int:pk>/delete/', views.PeriodDeleteView.as_view(), name='period_delete'),

    path('entries/', views.TimetableEntryListView.as_view(), name='entry_list'),
    path('entries/add/', views.PeriodCreateView.as_view(), name='entry_add'),   # ← safety net
    path('entries/<int:pk>/delete/', views.TimetableEntryDeleteView.as_view(), name='entry_delete'),

    path('auto-generate/', views.AutoGenerateTimetableView.as_view(), name='auto_generate'),

    path('my-schedule/', views.TeacherTimetableView.as_view(), name='teacher_schedule'),
    path('class-schedule/', views.StudentTimetableView.as_view(), name='student_schedule'),
]
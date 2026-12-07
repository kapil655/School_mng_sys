from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    path('',                       views.DashboardView.as_view(),              name='dashboard'),

    # Teacher: take student attendance
    path('take/',                  views.TakeStudentAttendanceView.as_view(),  name='take_student'),

    # Teacher/Admin: student attendance history
    path('students/',              views.StudentAttendanceListView.as_view(),  name='student_list'),

    # Teacher: self attendance
    path('self/',                  views.TeacherSelfAttendanceView.as_view(),  name='teacher_self'),

    # Admin: all teacher attendance
    path('teachers/',              views.TeacherAttendanceListView.as_view(),  name='teacher_list'),

    # Student: own attendance
    path('me/',                    views.MyAttendanceView.as_view(),           name='my_attendance'),

    
]
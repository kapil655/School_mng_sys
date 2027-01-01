from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    # Auth
    path('login/',           views.login_view,      name='login'),
    path('logout/',          views.logout_view,     name='logout'),
    path('register/',        views.register_view,   name='register'),
    path('api/teacher-subjects/', views.teacher_subjects_api,
         name='teacher_subjects_api'),

    # Master dashboard
    path('dashboard/',       views.dashboard,       name='dashboard'),

    # Teacher / student dashboard cards
    path('manage-teachers/', views.manage_teachers, name='manage_teachers'),
    path('manage-teachers/add/', views.add_teacher, name='add_teacher'),
    path('manage-teachers/<int:pk>/edit/', views.edit_teacher, name='edit_teacher'),
    path('manage-teachers/<int:pk>/delete/', views.delete_teacher, name='delete_teacher'),
    path('manage-teachers/<int:pk>/block/', views.block_teacher, name='block_teacher'),
    path('manage-teachers/<int:pk>/unblock/', views.unblock_teacher, name='unblock_teacher'),

    path('all-grades/', views.all_grades, name='all_grades'),
    path('all-grades/add/', views.add_grade, name='add_grade'),
    path('all-grades/<int:pk>/edit/', views.edit_grade, name='edit_grade'),
    path('all-grades/<int:pk>/delete/', views.delete_grade, name='delete_grade'),

    path('all-homework/', views.all_homework, name='all_homework'),
    path('all-homework/add/', views.add_homework, name='add_homework'),
    path('all-homework/<int:pk>/edit/', views.edit_homework, name='edit_homework'),
    path('all-homework/<int:pk>/delete/', views.delete_homework, name='delete_homework'),

    path('all-tests/', views.all_tests, name='all_tests'),
    path('all-tests/add/', views.add_test, name='add_test'),
    path('all-tests/<int:pk>/edit/', views.edit_test, name='edit_test'),
    path('all-tests/<int:pk>/delete/', views.delete_test, name='delete_test'),

    path('manage-students/', views.manage_students, name='manage_students'),
    path('manage-students/add/', views.add_student, name='add_student'),
    path('manage-students/<int:pk>/edit/', views.edit_student, name='edit_student'),
    path('manage-students/<int:pk>/delete/', views.delete_student, name='delete_student'),
    path('manage-students/<int:pk>/block/', views.block_student, name='block_student'),
    path('manage-students/<int:pk>/unblock/', views.unblock_student, name='unblock_student'),

    # Admin management
    path('admin/periods/', views.schedule_periods, name='schedule_periods'),
    path('admin/periods/add/', views.schedule_periods, name='period_add'),
    path('admin/periods/<int:pk>/edit/', views.schedule_periods, name='period_edit'),
    path('admin/periods/<int:pk>/delete/', views.delete_period, name='period_delete'),

    path('admin/publish-marks/', views.publish_marks, name='publish_marks'),

    path('admin/notices/', views.make_notices, name='make_notices'),
    path('admin/notices/add/', views.make_notices, name='notice_add'),
    path('admin/notices/<int:pk>/edit/', views.make_notices, name='notice_edit'),
    path('admin/notices/<int:pk>/delete/', views.delete_notice, name='notice_delete'),
    path('admin/notices/<int:pk>/pin/', views.toggle_notice_pin, name='notice_pin'),

    path('admin/exam-schedule/', views.exam_schedule, name='exam_schedule'),
    path('admin/exam-schedule/add/', views.exam_schedule, name='exam_schedule_add'),
    path('admin/exam-schedule/<int:pk>/edit/', views.exam_schedule, name='exam_schedule_edit'),
    path('admin/exam-schedule/<int:pk>/delete/', views.delete_exam_schedule, name='exam_schedule_delete'),

    path('admin/attendance/', views.attendance_overview, name='attendance_overview'),
    path('admin/school-events/', views.school_events, name='school_events'),
    path('admin/school-events/add/', views.school_events, name='school_event_add'),
    path('admin/school-events/<int:pk>/edit/', views.school_events, name='school_event_edit'),
    path('admin/school-events/<int:pk>/delete/', views.delete_school_event, name='school_event_delete'),
    path('admin/reports/', views.admin_reports, name='admin_reports'),

    # Profile
    path('profile/',         views.profile_view,    name='profile'),
    path('profile/edit/',    views.profile_edit,    name='profile_edit'),
    path('password/change/', views.password_change, name='password_change'),

    # Users (admin)
    path('users/',           views.user_list,       name='user_list'),
    path('users/<int:user_id>/block/', views.block_user, name='block_user'),
    path('users/<int:user_id>/unblock/', views.unblock_user, name='unblock_user'),
    path('users/<int:user_id>/remove/', views.remove_user, name='remove_user'),

    # Parent portal
    path('parent/dashboard/',                   views.parent_dashboard,     name='parent_dashboard'),
    path('parent/attendance/',                  views.parent_attendance,    name='parent_attendance'),
    path('parent/grades/',                      views.parent_grades,        name='parent_grades'),
    path('parent/results/',                     views.parent_results,       name='parent_results'),
    path('parent/fees/',                        views.parent_fees,          name='parent_fees'),
    path('parent/fees/<int:invoice_id>/pay/',   views.parent_pay_invoice,   name='parent_pay_invoice'),
    path('parent/homework/',                    views.parent_homework,      name='parent_homework'),
    path('parent/credit/<int:credit_id>/<str:action>/',
     views.parent_credit_decision,
     name='parent_credit_decision'),
]
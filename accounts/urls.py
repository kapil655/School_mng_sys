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
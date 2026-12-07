from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    # Auth
    path('login/',           views.login_view,      name='login'),
    path('logout/',          views.logout_view,     name='logout'),
    path('register/',        views.register_view,   name='register'),

    # Dashboard (role-aware: admin / teacher / student / fallback)
    path('dashboard/',       views.dashboard,       name='dashboard'),

    # Profile
    path('profile/',         views.profile_view,    name='profile'),
    path('profile/edit/',    views.profile_edit,    name='profile_edit'),
    path('password/change/', views.password_change, name='password_change'),

    # Users (admin)
    path('users/',           views.user_list,       name='user_list'),
]
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods

from .models import User, Profile
from .forms import LoginForm, RegisterForm, ProfileForm, UserForm
from .decorators import role_required


# ---------- AUTH ----------
@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        messages.success(request, f"Welcome back, {form.get_user().first_name}!")
        return redirect(request.GET.get('next') or 'accounts:dashboard')
    return render(request, 'accounts/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('accounts:login')


@require_http_methods(['GET', 'POST'])
def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        Profile.objects.create(user=user)
        messages.success(request, "Account created! Please log in.")
        return redirect('accounts:login')
    return render(request, 'accounts/register.html', {'form': form})


# ---------- DASHBOARD ----------
@login_required
def dashboard(request):
    return render(request, 'accounts/dashboard.html', {'user': request.user})


# ---------- PROFILE ----------
@login_required
def profile_view(request):
    return render(request, 'accounts/profile.html', {'user': request.user})


@login_required
@require_http_methods(['GET', 'POST'])
def profile_edit(request):
    user    = request.user
    profile, _ = Profile.objects.get_or_create(user=user)

    user_form    = UserForm(request.POST or None, request.FILES or None, instance=user)
    profile_form = ProfileForm(request.POST or None, instance=profile)

    if request.method == 'POST' and user_form.is_valid() and profile_form.is_valid():
        user_form.save()
        profile_form.save()
        messages.success(request, "Profile updated.")
        return redirect('accounts:profile')

    return render(request, 'accounts/profile_edit.html', {
        'user_form': user_form,
        'profile_form': profile_form,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed successfully.")
        return redirect('accounts:profile')
    return render(request, 'accounts/password_change.html', {'form': form})


# ---------- ADMIN: USER LIST ----------
@login_required
@role_required('SUPER_ADMIN', 'ADMIN')
def user_list(request):
    users = User.objects.all()
    return render(request, 'accounts/user_list.html', {'users': users})
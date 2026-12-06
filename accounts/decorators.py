from functools import wraps
from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def role_required(*allowed_roles):
    """
    Decorator that allows access only to logged-in users whose `role`
    is in `allowed_roles`. Redirects anonymous users to login and
    raises PermissionDenied (403) for logged-in users with the wrong role.

    Usage:
        @role_required('admin')
        def some_view(request): ...

        @role_required('admin', 'teacher')
        def another_view(request): ...
    """
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            user = request.user
            # superusers always pass
            if getattr(user, 'is_superuser', False):
                return view_func(request, *args, **kwargs)
            user_role = getattr(user, 'role', None)
            if user_role in allowed_roles:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied
        return _wrapped
    return decorator
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import UserProfile


def has_app_admin_access(user):
    if not user.is_authenticated or not user.is_active:
        return False
    return (
        user.is_superuser
        or user.is_staff
        or UserProfile.objects.filter(
            user_id=user.pk,
            role=UserProfile.Role.ADMIN,
        ).exists()
    )


def app_admin_required(view_func):
    @login_required
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        if not has_app_admin_access(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped_view

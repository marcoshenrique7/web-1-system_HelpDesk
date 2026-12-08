from .decorators import has_app_admin_access


def app_navigation(request):
    return {"can_manage_users": has_app_admin_access(request.user)}

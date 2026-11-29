from rest_framework.permissions import BasePermission


def role_permission(*allowed_roles):
    """Build a permission class. Admin is always allowed (decision: admin has every feature)."""

    class RolePermission(BasePermission):
        message = 'Your role does not permit this action.'

        def has_permission(self, request, view):
            user = request.user
            return bool(
                user and user.is_authenticated
                and (user.role == 'admin' or user.role in allowed_roles)
            )

    return RolePermission


IsAdmin = role_permission()                  # admin only
IsAuditor = role_permission('auditor')       # auditor or admin
IsTechnician = role_permission('technician') # technician or admin
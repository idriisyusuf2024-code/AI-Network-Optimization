"""Capability-based RBAC permission classes shared by every app.

Roles are intentionally coarse (7 fixed roles on `User.role`) so checks are
a single attribute comparison with no extra query. Fine-grained, per-model
overrides remain available through the standard Django Group/Permission
tables each role is mirrored to (see signals.py).
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import RoleChoices

WRITE_CAPABLE_ROLES = frozenset(
    {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.ADMINISTRATOR,
        RoleChoices.NOC_ENGINEER,
        RoleChoices.RF_ENGINEER,
        RoleChoices.OPERATIONS,
    }
)


def HasRole(*roles: str):
    """Return a DRF permission class that grants access only to the given
    roles. Usage: `permission_classes = [HasRole(RoleChoices.SUPER_ADMIN)]`.
    """

    role_set = frozenset(roles)

    class _HasRole(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in role_set)

    _HasRole.__name__ = f"HasRole({','.join(role_set)})"
    return _HasRole


IsSuperAdmin = HasRole(RoleChoices.SUPER_ADMIN)
IsAdminOrAbove = HasRole(RoleChoices.SUPER_ADMIN, RoleChoices.ADMINISTRATOR)
IsNOCOrAbove = HasRole(RoleChoices.SUPER_ADMIN, RoleChoices.ADMINISTRATOR, RoleChoices.NOC_ENGINEER)
IsRFEngineerOrAbove = HasRole(RoleChoices.SUPER_ADMIN, RoleChoices.ADMINISTRATOR, RoleChoices.RF_ENGINEER)
IsExecutiveOrAbove = HasRole(RoleChoices.SUPER_ADMIN, RoleChoices.ADMINISTRATOR, RoleChoices.EXECUTIVE)


class ReadOnlyOrWriteCapable(BasePermission):
    """Default permission for operational resources (towers, devices,
    customers, ...): any authenticated user can read; only roles in
    `write_roles` can create/update/delete.
    """

    write_roles = WRITE_CAPABLE_ROLES

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.role in self.write_roles

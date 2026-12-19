from rest_framework.permissions import SAFE_METHODS, BasePermission

ADMIN, HEADMASTER, TEACHER, FINANCE, PARENT = "ADMIN", "HEADMASTER", "TEACHER", "FINANCE", "PARENT"
STAFF = {ADMIN, HEADMASTER, TEACHER, FINANCE}
OFFICE = {ADMIN, HEADMASTER, FINANCE}


def role_permission(read, write):
    """Read methods need a role in `read`; everything else needs a role in `write`."""
    read, write = set(read), set(write)

    class RolePermission(BasePermission):
        def has_permission(self, request, view):
            u = request.user
            if not (u and getattr(u, "is_authenticated", False)):
                return False
            return u.role in (read if request.method in SAFE_METHODS else write)

    return RolePermission


def only(*roles):
    """Every method requires one of these roles."""
    return role_permission(roles, roles)

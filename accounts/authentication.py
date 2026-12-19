from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

# A user with a temporary password may only look at their own profile and change the password.
ALLOWED_WHILE_TEMPORARY = ("/api/me", "/api/me/password")


class AuthenticatedUser:
    is_authenticated = True

    def __init__(self, id, tenant_id, role, full_name):
        self.id = str(id)
        self.tenant_id = str(tenant_id)
        self.role = role
        self.full_name = full_name

    @property
    def pk(self):  # lets DRF throttles key on the signed-in person
        return self.id


class TenantJWTAuthentication(BaseAuthentication):
    """TenantMiddleware verified the token and chose the school. Here we re-check the person in the
    database on every request, so a disabled, removed or re-roled user loses access immediately."""

    def authenticate(self, request):
        claims = getattr(request._request, "token_claims", None)
        if not claims:
            return None
        from .models import User

        row = User.objects.filter(id=claims["sub"], is_enabled=True) \
            .values("id", "role", "full_name", "must_change_password").first()
        if row is None:
            raise AuthenticationFailed("This account is disabled or no longer exists.")
        if row["must_change_password"] and request.path not in ALLOWED_WHILE_TEMPORARY:
            raise PermissionDenied("You must change your temporary password before continuing.", code="password_change_required")
        return AuthenticatedUser(row["id"], claims["tenant"], row["role"], row["full_name"]), claims

    def authenticate_header(self, request):
        return "Bearer"

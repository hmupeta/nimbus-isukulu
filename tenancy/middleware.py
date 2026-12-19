import uuid

import jwt
from django.http import JsonResponse

from .context import tenant_context
from .tokens import decode_token


# Even a school whose subscription has expired can still sign in, read its records, see its bill, and change its password.
ALWAYS_OPEN = ("/api/auth/login", "/api/me", "/api/billing", "/api/webhooks/")


class TenantMiddleware:
    """Decides which school every request belongs to.
    - Request with a Bearer token: the school comes ONLY from the signed token. An X-Tenant-Slug
      header is ignored, so a logged-in user cannot switch schools.
    - Request without a token (login): the school comes from the X-Tenant-Slug header."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from .models import Tenant

        request.token_claims = None
        tenant_id = None
        auth = request.headers.get("Authorization", "")

        if auth.startswith("Bearer "):
            try:
                claims = decode_token(auth[7:])
                tenant_id = uuid.UUID(claims["tenant"])
            except (jwt.PyJWTError, KeyError, ValueError):
                return JsonResponse({"error": "Invalid or expired token"}, status=401)
            request.token_claims = claims
        else:
            slug = request.headers.get("X-Tenant-Slug", "").strip()
            if slug:
                tenant_id = (
                    Tenant.objects.filter(slug=slug, status="ACTIVE").values_list("id", flat=True).first()
                )
                if tenant_id is None:
                    return JsonResponse({"error": "Unknown school code"}, status=400)

        if tenant_id is None:
            return self.get_response(request)
        with tenant_context(tenant_id):
            if request.method not in ("GET", "HEAD", "OPTIONS") and not request.path.startswith(ALWAYS_OPEN):
                from billing.service import blocked_reason
                reason = blocked_reason()
                if reason:
                    return JsonResponse({"error": reason, "code": "subscription_required"}, status=402)
            return self.get_response(request)

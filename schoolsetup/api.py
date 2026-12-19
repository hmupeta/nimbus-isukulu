import os

from django.http import FileResponse, Http404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only

from tenancy.models import Tenant
from .models import SchoolProfile, profile_dict, school_logo_url


def current():
    p, _ = SchoolProfile.objects.get_or_create()
    return p


class SchoolProfileView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def _out(self, p, tenant):
        return {**profile_dict(p), "logoUrl": school_logo_url(tenant)}

    def get(self, request):
        tenant = Tenant.objects.get(id=request.user.tenant_id)
        return Response(self._out(current(), tenant))

    def post(self, request):
        return self.put(request)

    def put(self, request):
        if request.user.role != "ADMIN":
            raise PermissionDenied("Only the school admin sets the school type.")
        t = str(request.data.get("school_type") or "")
        if t not in SchoolProfile.Type.values:
            raise ValidationError({"schoolType": "Choose JUNIOR_SCHOOL, SCHOOL, COLLEGE or UNIVERSITY."})
        p = current()
        p.school_type = t
        f = request.FILES.get("logo")
        if f is not None:
            if os.path.splitext(f.name.lower())[1] not in (".png", ".jpg", ".jpeg", ".webp"):
                raise ValidationError({"logo": "Use a PNG, JPG or WebP picture."})
            if f.size > 2 * 1024 * 1024:
                raise ValidationError({"logo": "The logo must be 2 MB or smaller."})
            if p.logo:
                p.logo.delete(save=False)
            p.logo.save(f.name, f, save=False)
        if str(request.data.get("remove_logo", "")).lower() in ("1", "true", "yes") and p.logo:
            p.logo.delete(save=False)
            p.logo = None
        p.save()
        return Response(self._out(p, Tenant.objects.get(id=request.user.tenant_id)))


class PublicSchoolLogoView(APIView):
    """A school's logo is public branding: anyone can see it, so it can appear on the school's website and on documents."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug):
        tenant = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
        if tenant is None:
            raise Http404()
        from tenancy.context import tenant_context
        with tenant_context(tenant.id):
            p = SchoolProfile.objects.filter(tenant_id=tenant.id).first()
            if p is None or not p.logo:
                raise Http404()
            resp = FileResponse(p.logo.open("rb"))
            resp["Cache-Control"] = "public, max-age=3600"
            return resp

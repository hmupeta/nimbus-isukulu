from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from students.models import SchoolClass
from tenancy.context import tenant_context
from tenancy.models import Tenant
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Application


def app_dict(a, stages=False):
    d = {"id": str(a.id), "applicationNo": a.application_no, "name": f"{a.first_name} {a.last_name}", "status": a.status,
         "gender": a.gender, "dateOfBirth": a.date_of_birth, "applyingFor": a.applying_for_class.name if a.applying_for_class_id else None,
         "guardian": f"{a.guardian_first_name} {a.guardian_last_name}", "guardianPhone": a.guardian_phone, "guardianEmail": a.guardian_email,
         "screeningScore": float(a.screening_score) if a.screening_score is not None else None, "screeningNotes": a.screening_notes,
         "offerClass": a.offer_class.name if a.offer_class_id else None, "offerDeadline": a.offer_deadline,
         "enrolledAs": a.enrolled_student.admission_no if a.enrolled_student_id else None, "submittedAt": a.submitted_at}
    if stages:
        d["stages"] = [{"from": s.from_status, "to": s.to_status, "by": s.by.full_name if s.by_id else "online form",
                        "note": s.note, "at": s.at} for s in a.stages.select_related("by").order_by("at")]
    return d


class PublicApplyView(APIView):
    """The public application form. No login: the school is identified by its code in the address."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, slug):
        t = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
        if t is None:
            raise NotFound("This school is not taking applications online.")
        d = request.data
        with tenant_context(t.id):
            cls = SchoolClass.objects.filter(id=d.get("applying_for_class_id") or None).first() if d.get("applying_for_class_id") else None
            d = {**d, "applying_for_class_id": cls.id if cls else None}
            app = service.submit(d)
            return Response({"applicationNo": app.application_no, "message": "Thank you. Keep this number. The school will be in touch."}, status=201)


class ApplicationsView(APIView):
    permission_classes = [only(*service.STAFF)]

    def get(self, request):
        qs = Application.objects.select_related("applying_for_class", "offer_class", "enrolled_student").order_by("-submitted_at")
        if get_param(request, "status"):
            qs = qs.filter(status=get_param(request, "status"))
        return Response([app_dict(a) for a in qs[:300]])


class ApplicationDetailView(APIView):
    permission_classes = [only(*service.STAFF)]

    def get(self, request, pk):
        a = Application.objects.select_related("applying_for_class", "offer_class", "enrolled_student").filter(id=pk).first()
        if a is None:
            raise NotFound()
        return Response(app_dict(a, stages=True))


class TransitionView(APIView):
    """Screen, offer, decline, reject, or accept. Accepting enrols the student automatically."""
    permission_classes = [only(*service.STAFF)]

    def post(self, request, pk):
        a = Application.objects.select_related("applying_for_class", "offer_class", "enrolled_student").filter(id=pk).first()
        if a is None:
            raise NotFound()
        d = request.data
        to = str(d.get("to") or "")
        if to not in ("SCREENED", "OFFERED", "DECLINED", "REJECTED", "ACCEPTED"):
            raise ValidationError({"to": "Use SCREENED, OFFERED, ACCEPTED, DECLINED or REJECTED."})
        offer_class = SchoolClass.objects.filter(id=parse_uuid(d["offer_class_id"], "offerClassId")).first() if d.get("offer_class_id") else None
        deadline = None
        if d.get("offer_deadline"):
            import datetime
            try:
                deadline = datetime.date.fromisoformat(str(d["offer_deadline"]))
            except ValueError:
                raise ValidationError({"offerDeadline": "Use YYYY-MM-DD."})
        score = None
        if d.get("score") not in (None, ""):
            from decimal import Decimal, InvalidOperation
            try:
                score = Decimal(str(d["score"]))
            except InvalidOperation:
                raise ValidationError({"score": "Enter a number."})
        app = service.move(a, to, request.user, note=str(d.get("note") or ""), score=score, offer_class=offer_class, deadline=deadline)
        return Response(app_dict(Application.objects.select_related("applying_for_class", "offer_class", "enrolled_student").get(id=app.id), stages=True))


class PublicClassesView(APIView):
    """The class names a family may apply for. Names only: no student or staff details."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug):
        t = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
        if t is None:
            raise NotFound("This school is not taking applications online.")
        with tenant_context(t.id):
            return Response([{"id": str(c.id), "name": c.name} for c in SchoolClass.objects.order_by("name")])

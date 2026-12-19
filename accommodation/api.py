from decimal import Decimal, InvalidOperation

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import only
from portal.views import children_of
from students.models import Student, Term
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Allocation, Bed, Residence, Room

MANAGE = ("ADMIN", "HEADMASTER")
VIEW = ("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")


def residence_dict(r, term_id=None):
    return {"id": str(r.id), "name": r.name, "gender": r.gender, "wardenId": str(r.warden_id) if r.warden_id else None,
            "warden": r.warden.full_name if r.warden_id else None, "active": r.active, "feePerPeriod": float(r.fee_per_period),
            "rooms": [{"id": str(x.id), "name": x.name, "beds": [{"id": str(b.id), "label": b.label, "status": b.status} for b in x.beds.order_by("label")]}
                      for x in r.rooms.order_by("name")],
            "occupancy": service.occupancy(r, term_id)}


class ResidencesView(APIView):
    permission_classes = [only(*VIEW)]

    def get(self, request):
        term_id = get_param(request, "term_id")
        term_id = parse_uuid(term_id, "termId") if term_id else None
        qs = Residence.objects.select_related("warden").prefetch_related("rooms__beds").order_by("name")
        if request.user.role not in MANAGE:
            qs = qs.filter(warden_id=request.user.id) if request.user.role == "TEACHER" else qs.none()
        return Response([residence_dict(r, term_id) for r in qs])

    def post(self, request):
        if request.user.role not in MANAGE:
            raise PermissionDenied("Only the head teacher or admin creates residences.")
        d = request.data
        name = str(d.get("name") or "").strip()
        gender = str(d.get("gender") or "")
        if not name or gender not in Residence.Gender.values:
            raise ValidationError({"detail": "Give a name and a gender (MALE or FEMALE)."})
        warden = User.objects.filter(id=parse_uuid(d["warden_id"], "wardenId"), is_enabled=True).exclude(role="PARENT").first() if d.get("warden_id") else None
        r = Residence.objects.create(name=name[:100], gender=gender, warden=warden)
        return Response(residence_dict(r), status=201)


class RoomsView(APIView):
    permission_classes = [only(*MANAGE)]

    def post(self, request):
        r = Residence.objects.filter(id=parse_uuid(request.data.get("residence_id"), "residenceId")).first()
        if r is None:
            raise NotFound()
        name = str(request.data.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": "Name the room."})
        room, _ = Room.objects.get_or_create(residence=r, name=name[:40])
        # beds_count creates beds 1..n in one step; more beds can be added later
        n = int(request.data.get("beds_count") or 0)
        for i in range(1, n + 1):
            Bed.objects.get_or_create(room=room, label=f"B{i}")
        return Response(residence_dict(r), status=201)


class BedStatusView(APIView):
    permission_classes = [only(*MANAGE)]

    def post(self, request, pk):
        b = Bed.objects.filter(id=pk).first()
        if b is None:
            raise NotFound()
        status = str(request.data.get("status") or "")
        if status not in Bed.Status.values:
            raise ValidationError({"status": "Use AVAILABLE or OUT_OF_SERVICE."})
        b.status = status
        b.save()
        return Response({"id": str(b.id), "status": b.status})


class AllocationsView(APIView):
    permission_classes = [only(*VIEW)]

    def get(self, request):
        qs = Allocation.objects.filter(ended=False).select_related("student", "bed__room__residence", "term")
        if request.user.role == "TEACHER":
            qs = qs.filter(bed__room__residence__warden_id=request.user.id)
        elif request.user.role not in MANAGE:
            qs = qs.none()
        if get_param(request, "term_id"):
            qs = qs.filter(term_id=parse_uuid(get_param(request, "term_id"), "termId"))
        return Response([{"id": str(a.id), "studentId": str(a.student_id), "student": f"{a.student.first_name} {a.student.last_name}",
                          "gender": a.student.gender, "residence": a.bed.room.residence.name, "room": a.bed.room.name, "bed": a.bed.label,
                          "bedId": str(a.bed_id), "term": a.term.name, "startDate": a.start_date} for a in qs.order_by("bed__room__residence__name", "bed__room__name", "bed__label")])

    def post(self, request):
        d = request.data
        st = Student.objects.filter(id=parse_uuid(d.get("student_id"), "studentId")).first()
        bed = Bed.objects.select_related("room__residence").filter(id=parse_uuid(d.get("bed_id"), "bedId")).first()
        term = Term.objects.filter(id=parse_uuid(d.get("term_id"), "termId")).first()
        if not (st and bed and term):
            raise NotFound("Student, bed or term not found.")
        a = service.allocate(st, bed, term, request.user)
        return Response({"id": str(a.id), "student": f"{st.first_name} {st.last_name}", "residence": bed.room.residence.name,
                         "room": bed.room.name, "bed": bed.label}, status=201)


class EndAllocationView(APIView):
    permission_classes = [only(*VIEW)]

    def post(self, request, pk):
        a = Allocation.objects.select_related("bed__room__residence").filter(id=pk).first()
        if a is None:
            raise NotFound()
        service.end(a, request.user)
        return Response({"ended": True, "endDate": a.end_date})


class ChildAccommodationView(APIView):
    """Parents see their child's bed for the current term."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        a = Allocation.objects.filter(student=child, ended=False).select_related("bed__room__residence", "term").first()
        if a is None:
            return Response({"boarder": False})
        return Response({"boarder": True, "residence": a.bed.room.residence.name, "room": a.bed.room.name, "bed": a.bed.label,
                         "term": a.term.name, "since": a.start_date})


class ResidenceDetailView(APIView):
    """Head teacher or admin sets a residence's fee, warden, name, or whether it is open."""
    permission_classes = [only(*MANAGE)]

    def patch(self, request, pk):
        r = Residence.objects.filter(id=pk).first()
        if r is None:
            raise NotFound()
        d = request.data
        if "fee_per_period" in d:
            try:
                fee = Decimal(str(d["fee_per_period"]))
            except (InvalidOperation, TypeError):
                raise ValidationError({"feePerPeriod": "Enter the fee as a number."})
            if fee < 0:
                raise ValidationError({"feePerPeriod": "The fee cannot be negative."})
            r.fee_per_period = fee
        if "name" in d and str(d["name"]).strip():
            r.name = str(d["name"]).strip()[:100]
        if "active" in d:
            r.active = bool(d["active"])
        if "warden_id" in d:
            r.warden = User.objects.filter(id=d["warden_id"], is_enabled=True).exclude(role="PARENT").first() if d["warden_id"] else None
        r.save()
        return Response(residence_dict(r))


from accommodation.models import Exeat, RollCall, RollMark  # noqa: E402
from accommodation import service as acc_service  # noqa: E402
from django.utils import timezone as _tz  # noqa: E402


def _day(v):
    import datetime as _dt
    try:
        return _dt.date.fromisoformat(str(v or _tz.localdate().isoformat()))
    except ValueError:
        raise ValidationError({"date": "Use the format YYYY-MM-DD."})


def exeat_dict(e):
    return {"id": str(e.id), "student": f"{e.student.first_name} {e.student.last_name}", "studentId": str(e.student_id),
            "residence": e.residence.name, "outDate": e.out_date, "returnDate": e.return_date, "reason": e.reason,
            "status": e.status, "signedOutAt": e.signed_out_at, "returnedAt": e.returned_at, "returnedLate": e.returned_late}


class RollCallView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        res = Residence.objects.filter(id=parse_uuid(get_param(request, "residence_id"), "residenceId")).first()
        if res is None:
            raise NotFound()
        return Response(_roll_payload(res, _day(get_param(request, "date")), request.user))

    def post(self, request):
        res = Residence.objects.filter(id=parse_uuid(request.data.get("residence_id"), "residenceId")).first()
        if res is None:
            raise NotFound()
        day = _day(request.data.get("date"))
        acc_service.take_roll(res, day, request.data.get("marks") or [], request.user)
        return Response(_roll_payload(res, day, request.user), status=201)


def _roll_payload(res, day, user):
    if True:
        if not acc_service.can_manage(user, res):
            raise PermissionDenied("Only this residence's warden takes the roll.")
        roll = RollCall.objects.filter(residence=res, date=day).first()
        marks = {str(m.student_id): m for m in RollMark.objects.filter(roll=roll)} if roll else {}
        rows = []
        for a in acc_service.boarders(res).order_by("student__last_name", "student__first_name"):
            m = marks.get(str(a.student_id))
            ex = acc_service.covering_exeat(a.student, day)
            rows.append({"studentId": str(a.student_id), "name": f"{a.student.first_name} {a.student.last_name}", "bed": a.bed.label,
                         "room": a.bed.room.name, "status": m.status if m else None, "note": m.note if m else "",
                         "exeat": exeat_dict(ex) if ex else None})
        return {"residence": res.name, "date": day, "marked": roll is not None, "rows": rows}


class ExeatsView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        qs = Exeat.objects.select_related("student", "residence").order_by("-out_date")
        if request.user.role == "TEACHER":
            qs = qs.filter(residence__warden_id=request.user.id)
        return Response([exeat_dict(e) for e in qs[:200]])

    def post(self, request):
        d = request.data
        st = Student.objects.filter(id=parse_uuid(d.get("student_id"), "studentId")).first()
        if st is None:
            raise NotFound()
        ex = acc_service.request_exeat(st, _day(d.get("out_date")), _day(d.get("return_date")), str(d.get("reason") or ""), request.user)
        return Response(exeat_dict(ex), status=201)


class ExeatActionView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def post(self, request, pk, action):
        ex = Exeat.objects.select_related("student", "residence").filter(id=pk).first()
        if ex is None:
            raise NotFound()
        if action in ("approve", "reject"):
            ex = acc_service.decide_exeat(ex, "APPROVE" if action == "approve" else "REJECT", request.user)
        else:
            ex = acc_service.exeat_step(ex, action, request.user)
        return Response(exeat_dict(ex))


class ChildExeatsView(APIView):
    """Parents see the exits their child makes. Junior schools only; parents do not approve them."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        if not acc_service.exeats_enabled():
            return Response({"enabled": False, "exeats": []})
        qs = Exeat.objects.filter(student=child).select_related("student", "residence").order_by("-out_date")
        return Response({"enabled": True, "exeats": [exeat_dict(e) for e in qs]})

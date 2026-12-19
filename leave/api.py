import datetime

from django.utils import timezone
from django.db.models import Q
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only

from .models import DEFAULT_LEAVE_TYPES, LeaveRequest, LeaveType

DECIDERS = ("ADMIN", "HEADMASTER")


def ensure_types():
    for name, days, paid, doc in DEFAULT_LEAVE_TYPES:
        LeaveType.objects.get_or_create(name=name, defaults={"days_per_year": days, "paid": paid, "needs_document": doc})


def type_dict(t):
    return {"id": str(t.id), "name": t.name, "daysPerYear": t.days_per_year, "paid": t.paid, "needsDocument": t.needs_document, "active": t.active}


def req_dict(r):
    return {"id": str(r.id), "staffId": str(r.staff_id), "staffName": r.staff.full_name, "leaveType": r.leave_type.name,
            "leaveTypeId": str(r.leave_type_id), "startDate": r.start_date, "endDate": r.end_date, "days": r.days,
            "reason": r.reason, "documentNote": r.document_note, "status": r.status, "decisionNote": r.decision_note,
            "decidedAt": r.decided_at, "createdAt": r.created_at}


def working_days(start, end):
    """Calendar days inclusive, minus weekends. Public holidays are not yet modelled."""
    n, d = 0, start
    while d <= end:
        if d.weekday() < 5:
            n += 1
        d += datetime.timedelta(days=1)
    return n


def used_days(user_id, leave_type, year):
    qs = LeaveRequest.objects.filter(staff_id=user_id, leave_type=leave_type, status="APPROVED", start_date__year=year)
    return sum(r.days for r in qs)


class LeaveTypesView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")]

    def get(self, request):
        ensure_types()
        return Response([type_dict(t) for t in LeaveType.objects.order_by("name")])

    def post(self, request):
        if request.user.role != "ADMIN":
            raise PermissionDenied("Only the school admin configures leave types.")
        d = request.data
        name = str(d.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": "Give the leave type a name."})
        days = d.get("days_per_year")
        t, created = LeaveType.objects.update_or_create(name=name, defaults={
            "days_per_year": int(days) if days not in (None, "") else None,
            "paid": bool(d.get("paid", True)), "needs_document": bool(d.get("needs_document", False)), "active": bool(d.get("active", True))})
        return Response(type_dict(t), status=201 if created else 200)


class LeaveRequestsView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")]

    def get(self, request):
        qs = LeaveRequest.objects.select_related("staff", "leave_type")
        if request.user.role not in DECIDERS:
            qs = qs.filter(staff_id=request.user.id)
        return Response([req_dict(r) for r in qs.order_by("-created_at")[:300]])

    def post(self, request):
        ensure_types()
        d = request.data
        lt = LeaveType.objects.filter(id=d.get("leave_type_id") or None, active=True).first() if d.get("leave_type_id") else None
        if lt is None:
            raise ValidationError({"leaveType": "Choose an active leave type."})
        try:
            start = datetime.date.fromisoformat(str(d.get("start_date")))
            end = datetime.date.fromisoformat(str(d.get("end_date")))
        except (TypeError, ValueError):
            raise ValidationError({"dates": "Give the start and end dates (YYYY-MM-DD)."})
        if end < start:
            raise ValidationError({"dates": "The end date cannot be before the start date."})
        days = working_days(start, end)
        if days == 0:
            raise ValidationError({"dates": "That period has no working days."})
        clash = LeaveRequest.objects.filter(staff_id=request.user.id, status__in=["PENDING", "APPROVED"], start_date__lte=end, end_date__gte=start).exists()
        if clash:
            raise ValidationError({"dates": "You already have leave requested or approved for part of this period."})
        if lt.days_per_year is not None and used_days(request.user.id, lt, start.year) + days + pending_days(request.user.id, lt, start.year) > lt.days_per_year:
            left = lt.days_per_year - used_days(request.user.id, lt, start.year) - pending_days(request.user.id, lt, start.year)
            raise ValidationError({"days": f"Not enough {lt.name.lower()} left this year: {max(left, 0)} day(s) remaining, this request needs {days}."})
        if lt.needs_document and days > 2 and not str(d.get("document_note") or "").strip():
            raise ValidationError({"documentNote": f"{lt.name} longer than 2 days needs a note or medical certificate reference."})
        r = LeaveRequest.objects.create(staff_id=request.user.id, leave_type=lt, start_date=start, end_date=end, days=days,
                                        reason=str(d.get("reason") or "")[:300], document_note=str(d.get("document_note") or "")[:200])
        return Response(req_dict(r), status=201)


def pending_days(user_id, leave_type, year):
    return sum(r.days for r in LeaveRequest.objects.filter(staff_id=user_id, leave_type=leave_type, status="PENDING", start_date__year=year))


class LeaveDecideView(APIView):
    permission_classes = [only(*DECIDERS)]

    def post(self, request, pk):
        r = LeaveRequest.objects.select_related("staff", "leave_type").filter(id=pk).first()
        if r is None:
            raise NotFound()
        if r.status != "PENDING":
            raise ValidationError({"detail": "Only a pending request can be decided."})
        action = str(request.data.get("action") or "")
        if action not in ("APPROVE", "REJECT"):
            raise ValidationError({"action": "Use APPROVE or REJECT."})
        if str(r.staff_id) == str(request.user.id):
            raise PermissionDenied("You cannot approve your own leave.")
        r.status = "APPROVED" if action == "APPROVE" else "REJECTED"
        r.decided_by_id, r.decided_at = request.user.id, timezone.now()
        r.decision_note = str(request.data.get("note") or "")[:200]
        r.save()
        return Response(req_dict(r))


class CancelLeaveView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")]

    def post(self, request, pk):
        r = LeaveRequest.objects.select_related("staff", "leave_type").filter(id=pk, staff_id=request.user.id).first()
        if r is None:
            raise NotFound()
        if r.status not in ("PENDING", "APPROVED") or r.start_date < timezone.localdate():
            raise ValidationError({"detail": "Only future pending or approved leave can be cancelled."})
        r.status = "CANCELLED"
        r.save()
        return Response(req_dict(r))


class LeaveBalanceView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")]

    def get(self, request):
        ensure_types()
        year = timezone.localdate().year
        out = []
        for t in LeaveType.objects.filter(active=True).order_by("name"):
            used, pend = used_days(request.user.id, t, year), pending_days(request.user.id, t, year)
            out.append({"leaveType": t.name, "allowance": t.days_per_year, "used": used, "pending": pend,
                        "remaining": None if t.days_per_year is None else max(t.days_per_year - used - pend, 0)})
        return Response({"year": year, "balances": out})

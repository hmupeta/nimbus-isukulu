import datetime
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import only
from portal.views import children_of
from students.models import Student, Term
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Enrolment, Route, Stop, Trip, TripEvent, Vehicle

MANAGE = ("ADMIN", "HEADMASTER")
STAFF = ("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")


def route_dict(r):
    return {"id": str(r.id), "name": r.name, "vehicleId": str(r.vehicle_id) if r.vehicle_id else None,
            "vehicle": r.vehicle.registration if r.vehicle_id else None, "driverId": str(r.driver_id) if r.driver_id else None,
            "driver": r.driver.full_name if r.driver_id else None, "active": r.active,
            "stops": [{"id": str(s.id), "name": s.name, "order": s.order} for s in r.stops.all()],
            "riders": r.enrolments.filter(ended=False).count()}


class SettingsView(APIView):
    permission_classes = [only(*MANAGE)]

    def get(self, request):
        return Response({"unlockPercent": float(service.settings_for().unlock_percent)})

    def put(self, request):
        try:
            v = Decimal(str(request.data.get("unlock_percent")))
            if not 0 <= v <= 100:
                raise InvalidOperation
        except (InvalidOperation, TypeError):
            raise ValidationError({"unlockPercent": "Enter a percentage from 0 to 100."})
        s = service.settings_for()
        s.unlock_percent = v
        s.save()
        return Response({"unlockPercent": float(v)})


class VehiclesView(APIView):
    permission_classes = [only(*MANAGE, "TEACHER", "FINANCE")]

    def get(self, request):
        return Response([{"id": str(v.id), "registration": v.registration, "capacity": v.capacity, "active": v.active}
                         for v in Vehicle.objects.order_by("registration")])

    def post(self, request):
        if request.user.role not in MANAGE:
            raise PermissionDenied("Only the head teacher or admin adds vehicles.")
        reg = str(request.data.get("registration") or "").strip().upper()
        if not reg:
            raise ValidationError({"registration": "Enter the vehicle registration."})
        v, _ = Vehicle.objects.update_or_create(registration=reg, defaults={"capacity": int(request.data.get("capacity") or 30), "active": True})
        return Response({"id": str(v.id), "registration": v.registration, "capacity": v.capacity, "active": v.active}, status=201)


class RoutesView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        return Response([route_dict(r) for r in Route.objects.select_related("vehicle", "driver").order_by("name")])

    def post(self, request):
        if request.user.role not in MANAGE:
            raise PermissionDenied("Only the head teacher or admin creates routes.")
        d = request.data
        name = str(d.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": "Give the route a name."})
        r = Route.objects.create(name=name[:100], vehicle=Vehicle.objects.filter(id=d.get("vehicle_id") or None).first() if d.get("vehicle_id") else None,
                                 driver=User.objects.filter(id=d.get("driver_id") or None).first() if d.get("driver_id") else None)
        for i, stop in enumerate([s for s in (d.get("stops") or []) if str(s).strip()]):
            Stop.objects.create(route=r, name=str(stop).strip()[:120], order=i + 1)
        return Response(route_dict(r), status=201)


class RouteDetailView(APIView):
    """Head teacher changes a route: its vehicle, driver, and the ordered stops. Assigning a driver is per route."""
    permission_classes = [only(*MANAGE)]

    def put(self, request, pk):
        r = Route.objects.filter(id=pk).first()
        if r is None:
            raise NotFound()
        d = request.data
        if "vehicle_id" in d:
            r.vehicle = Vehicle.objects.filter(id=d["vehicle_id"]).first() if d["vehicle_id"] else None
        if "driver_id" in d:
            r.driver = User.objects.filter(id=d["driver_id"], is_enabled=True).exclude(role="PARENT").first() if d["driver_id"] else None
        if "stops" in d:
            if Enrolment.objects.filter(route=r, ended=False).exists() and not d.get("stops"):
                raise ValidationError({"stops": "Students are riding this route, so it needs stops."})
            r.stops.all().delete()
            for i, stop in enumerate([s for s in d["stops"] if str(s).strip()]):
                Stop.objects.create(route=r, name=str(stop).strip()[:120], order=i + 1)
        r.save()
        return Response(route_dict(r))


class EnrolmentsView(APIView):
    """Riders. A student can only be placed on a route once the transport share of the fee is paid."""
    permission_classes = [only(*MANAGE)]

    def get(self, request):
        qs = Enrolment.objects.filter(ended=False).select_related("student", "route", "pickup", "dropoff", "term")
        if get_param(request, "route_id"):
            qs = qs.filter(route_id=parse_uuid(get_param(request, "route_id"), "routeId"))
        return Response([{"id": str(e.id), "studentId": str(e.student_id), "student": f"{e.student.first_name} {e.student.last_name}",
                          "className": e.student.school_class.name if e.student.school_class_id else "", "route": e.route.name,
                          "routeId": str(e.route_id), "pickup": e.pickup.name, "dropoff": e.dropoff.name, "term": e.term.name}
                         for e in qs.order_by("student__last_name")])

    def post(self, request):
        d = request.data
        st = Student.objects.filter(id=parse_uuid(d.get("student_id"), "studentId")).first()
        term = Term.objects.filter(id=parse_uuid(d.get("term_id"), "termId")).first()
        route = Route.objects.filter(id=parse_uuid(d.get("route_id"), "routeId")).first()
        pickup = Stop.objects.filter(id=parse_uuid(d.get("pickup_id"), "pickupId"), route=route).first() if route else None
        dropoff = Stop.objects.filter(id=parse_uuid(d.get("dropoff_id"), "dropoffId"), route=route).first() if route else None
        if not (st and term and route and pickup and dropoff):
            raise ValidationError({"detail": "Choose the student, term, route, and a pickup and drop-off stop on that route."})
        g = service.gate(st, term)
        if not g["unlocked"]:
            raise ValidationError({"detail": g["reason"], "gate": g})
        if Enrolment.objects.filter(student=st, term=term, ended=False).exists():
            raise ValidationError({"detail": "This student already rides a route this term."})
        e = Enrolment.objects.create(student=st, term=term, route=route, pickup=pickup, dropoff=dropoff)
        return Response({"id": str(e.id), "route": route.name}, status=201)


class EndEnrolmentView(APIView):
    permission_classes = [only(*MANAGE)]

    def post(self, request, pk):
        e = Enrolment.objects.filter(id=pk, ended=False).first()
        if e is None:
            raise NotFound()
        e.ended = True
        e.save()
        return Response({"ended": True})


class GateView(APIView):
    permission_classes = [only(*MANAGE)]

    def get(self, request):
        st = Student.objects.filter(id=parse_uuid(get_param(request, "student_id"), "studentId")).first()
        term = Term.objects.filter(id=parse_uuid(get_param(request, "term_id"), "termId")).first()
        if not (st and term):
            raise NotFound()
        return Response(service.gate(st, term))


class TripsView(APIView):
    """Drivers see their own routes. Starting a trip creates the trip for today; the manifest lists its riders."""
    permission_classes = [only(*STAFF)]

    def get(self, request):
        qs = Trip.objects.select_related("route", "route__driver").order_by("-date", "-started_at")
        if request.user.role not in MANAGE:
            qs = qs.filter(route__driver_id=request.user.id)
        return Response([{"id": str(t.id), "routeId": str(t.route_id), "route": t.route.name, "date": t.date, "session": t.session,
                          "startedAt": t.started_at, "endedAt": t.ended_at} for t in qs[:100]])

    def post(self, request):
        d = request.data
        route = Route.objects.filter(id=parse_uuid(d.get("route_id"), "routeId")).first()
        if route is None:
            raise NotFound("Route not found.")
        service.ensure_can_run(request.user, route)
        session = str(d.get("session") or "MORNING")
        if session not in Trip.Session.values:
            raise ValidationError({"session": "Use MORNING or AFTERNOON."})
        trip, created = Trip.objects.get_or_create(route=route, date=timezone.localdate(), session=session, defaults={"started_by_id": request.user.id})
        return Response({"id": str(trip.id), "route": route.name, "date": trip.date, "session": trip.session, "created": created}, status=201 if created else 200)


def manifest(trip):
    riders = Enrolment.objects.filter(route=trip.route, ended=False).select_related("student", "pickup", "dropoff").order_by("student__last_name")
    events = {}
    for ev in trip.events.select_related("student").order_by("recorded_at"):
        events.setdefault(str(ev.student_id), []).append({"kind": ev.kind, "at": ev.recorded_at, "stop": ev.stop.name if ev.stop_id else None})
    return [{"studentId": str(e.student_id), "name": f"{e.student.first_name} {e.student.last_name}", "pickup": e.pickup.name,
             "dropoff": e.dropoff.name, "events": events.get(str(e.student_id), [])} for e in riders]


class ManifestView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request, pk):
        t = Trip.objects.select_related("route").filter(id=pk).first()
        if t is None:
            raise NotFound()
        service.ensure_can_run(request.user, t.route)
        return Response({"tripId": str(t.id), "route": t.route.name, "date": t.date, "session": t.session, "riders": manifest(t)})


class TripEventView(APIView):
    """Boarded, dropped off or absent. Each is a new record, stamped with the time, the stop, and who recorded it."""
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        t = Trip.objects.select_related("route").filter(id=pk).first()
        if t is None:
            raise NotFound()
        service.ensure_can_run(request.user, t.route)
        if t.ended_at:
            raise ValidationError({"detail": "This trip has ended. Start a new trip to record more."})
        kind = str(request.data.get("kind") or "")
        if kind not in TripEvent.Kind.values:
            raise ValidationError({"kind": "Use BOARDED, DROPPED or ABSENT."})
        e = Enrolment.objects.filter(route=t.route, ended=False, student_id=parse_uuid(request.data.get("student_id"), "studentId")).select_related("pickup", "dropoff").first()
        if e is None:
            raise ValidationError({"studentId": "This student is not a rider on this route."})
        stop = e.pickup if kind == "BOARDED" else e.dropoff if kind == "DROPPED" else None
        TripEvent.objects.create(trip=t, student_id=e.student_id, kind=kind, stop=stop, recorded_by_id=request.user.id)
        return Response({"recorded": True, "kind": kind})


class EndTripView(APIView):
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        t = Trip.objects.select_related("route").filter(id=pk).first()
        if t is None:
            raise NotFound()
        service.ensure_can_run(request.user, t.route)
        if not t.ended_at:
            t.ended_at = timezone.now()
            t.save()
        return Response({"ended": True, "endedAt": t.ended_at})


class ChildTransportView(APIView):
    """Parents see their child's route, stops, and each trip's boarding and drop-off times."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        e = Enrolment.objects.filter(student=child, ended=False).select_related("route", "pickup", "dropoff", "term").first()
        trips = []
        for ev_trip in Trip.objects.filter(route__enrolments__student=child).distinct().order_by("-date", "-started_at")[:30]:
            evs = [{"kind": x.kind, "at": x.recorded_at, "stop": x.stop.name if x.stop_id else None}
                   for x in ev_trip.events.filter(student=child).order_by("recorded_at")]
            trips.append({"date": ev_trip.date, "session": ev_trip.session, "route": ev_trip.route.name, "events": evs})
        return Response({"enrolled": e is not None,
                         "route": e.route.name if e else None, "pickup": e.pickup.name if e else None,
                         "dropoff": e.dropoff.name if e else None, "driver": e.route.driver.full_name if e and e.route.driver_id else None,
                         "trips": trips})

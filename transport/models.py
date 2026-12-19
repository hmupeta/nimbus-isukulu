from django.db import models

from tenancy.models import TenantModel


class TransportSettings(TenantModel):
    """The school's rule for unlocking transport: the share of the transport fee that must be paid first."""
    unlock_percent = models.DecimalField(max_digits=5, decimal_places=2, default=50)


class Vehicle(TenantModel):
    registration = models.CharField(max_length=30)
    capacity = models.IntegerField(default=30)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "registration"], name="uniq_vehicle_registration")]


class Route(TenantModel):
    name = models.CharField(max_length=100)
    vehicle = models.ForeignKey(Vehicle, null=True, blank=True, on_delete=models.SET_NULL, related_name="routes")
    driver = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="driven_routes")
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_route_name")]


class Stop(TenantModel):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    name = models.CharField(max_length=120)
    order = models.IntegerField()

    class Meta:
        ordering = ["order"]


class Enrolment(TenantModel):
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="transport")
    term = models.ForeignKey("students.Term", on_delete=models.PROTECT, related_name="+")
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="enrolments")
    pickup = models.ForeignKey(Stop, on_delete=models.PROTECT, related_name="+")
    dropoff = models.ForeignKey(Stop, on_delete=models.PROTECT, related_name="+")
    ended = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "student", "term"], condition=models.Q(ended=False), name="one_active_transport_per_term")]


class Trip(TenantModel):
    class Session(models.TextChoices):
        MORNING = "MORNING"
        AFTERNOON = "AFTERNOON"

    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="trips")
    date = models.DateField()
    session = models.CharField(max_length=10, choices=Session.choices)
    started_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "route", "date", "session"], name="uniq_trip_per_route_session")]


class TripEvent(TenantModel):
    """Every boarding, drop-off or absence is a new entry with its time. Nothing is edited or deleted."""
    class Kind(models.TextChoices):
        BOARDED = "BOARDED"
        DROPPED = "DROPPED"
        ABSENT = "ABSENT"

    trip = models.ForeignKey(Trip, on_delete=models.PROTECT, related_name="events")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    stop = models.ForeignKey(Stop, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    recorded_at = models.DateTimeField(auto_now_add=True)

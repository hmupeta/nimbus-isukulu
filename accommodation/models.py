from django.db import models
from django.db.models import Q

from tenancy.models import TenantModel


class Residence(TenantModel):
    """A boarding house or hall. Each residence takes one gender only: boys or girls."""
    class Gender(models.TextChoices):
        MALE = "MALE"
        FEMALE = "FEMALE"

    name = models.CharField(max_length=100)
    gender = models.CharField(max_length=6, choices=Gender.choices)
    warden = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    fee_per_period = models.DecimalField(max_digits=12, decimal_places=2, default=0)   # per term or semester
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_residence_name")]


class Room(TenantModel):
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="rooms")
    name = models.CharField(max_length=40)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "residence", "name"], name="uniq_room_name")]


class Bed(TenantModel):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE"
        OUT_OF_SERVICE = "OUT_OF_SERVICE"

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="beds")
    label = models.CharField(max_length=20)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.AVAILABLE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "room", "label"], name="uniq_bed_label")]


class Allocation(TenantModel):
    """A student's bed for a term. One active allocation per student per term, and one occupant per bed per term."""
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="bed_allocations")
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="allocations")
    term = models.ForeignKey("students.Term", on_delete=models.PROTECT, related_name="+")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    ended = models.BooleanField(default=False)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "student", "term"], condition=Q(ended=False), name="one_active_bed_per_student_term"),
            models.UniqueConstraint(fields=["tenant", "bed", "term"], condition=Q(ended=False), name="one_occupant_per_bed_term"),
        ]


class AccommodationCharge(TenantModel):
    """Each bed fee is charged to the student's term invoice once, and kept here as the record."""
    allocation = models.OneToOneField(Allocation, on_delete=models.PROTECT, related_name="charge")
    invoice = models.ForeignKey("fees.Invoice", on_delete=models.PROTECT, related_name="accommodation_charges")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    charged_at = models.DateTimeField(auto_now_add=True)


class RollCall(TenantModel):
    """One night roll call per residence per night, marked by the warden. Corrections are kept, never overwritten."""
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="rolls")
    date = models.DateField()
    marked_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "residence", "date"], name="uniq_roll_per_residence_night")]


class RollMark(TenantModel):
    class Status(models.TextChoices):
        IN = "IN"
        OUT = "OUT"            # on an approved exeat
        INFIRMARY = "INFIRMARY"
        ABSENT = "ABSENT"      # not in the residence and not on an exeat

    roll = models.ForeignKey(RollCall, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices)
    note = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "roll", "student"], name="uniq_roll_mark_per_student")]


class RollChange(TenantModel):
    mark = models.ForeignKey(RollMark, on_delete=models.CASCADE, related_name="changes")
    old_status = models.CharField(max_length=10)
    new_status = models.CharField(max_length=10)
    changed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    changed_at = models.DateTimeField(auto_now_add=True)


class Exeat(TenantModel):
    """Permission for a boarder to leave the residence for a period. Junior schools only."""
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED"
        APPROVED = "APPROVED"
        REJECTED = "REJECTED"
        OUT = "OUT"
        RETURNED = "RETURNED"
        CANCELLED = "CANCELLED"

    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="exeats")
    residence = models.ForeignKey(Residence, on_delete=models.PROTECT, related_name="exeats")
    out_date = models.DateField()
    return_date = models.DateField()
    reason = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    requested_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    signed_out_at = models.DateTimeField(null=True, blank=True)
    returned_at = models.DateTimeField(null=True, blank=True)
    returned_late = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

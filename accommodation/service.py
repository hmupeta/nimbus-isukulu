import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounting import services as ledger
from accounting.chart import RECEIVABLE, ensure_chart

from .models import AccommodationCharge, Allocation, Bed, Residence

GENDER_WORD = {"MALE": "Male", "FEMALE": "Female"}
ACCOM_INCOME = "4030"


def can_manage(user, residence=None):
    """Head teacher and admin manage everything. The residence's warden allocates beds in their own residence."""
    if user.role in ("ADMIN", "HEADMASTER"):
        return True
    return residence is not None and residence.warden_id is not None and str(residence.warden_id) == str(user.id)


def allocate(student, bed, term, user):
    residence = bed.room.residence
    if not can_manage(user, residence):
        raise PermissionDenied("Only the head teacher, the admin, or this residence's warden allocates beds here.")
    if not residence.active:
        raise ValidationError({"bed": "This residence is closed."})
    if bed.status != Bed.Status.AVAILABLE:
        raise ValidationError({"bed": "That bed is out of service."})
    # Gender rule: a residence takes one gender only. Mismatches are blocked, not just flagged.
    if not student.gender:
        raise ValidationError({"student": f"Record {student.first_name}'s gender before allocating a bed."})
    if student.gender != GENDER_WORD[residence.gender]:
        raise ValidationError({"student": f"{residence.name} is for {GENDER_WORD[residence.gender].lower()} students only."})
    with transaction.atomic():
        if Allocation.objects.filter(student=student, term=term, ended=False).exists():
            raise ValidationError({"student": "This student already has a bed for this term."})
        if Allocation.objects.filter(bed=bed, term=term, ended=False).exists():
            raise ValidationError({"bed": "That bed is already taken for this term."})
        a = Allocation.objects.create(student=student, bed=bed, term=term, start_date=timezone.localdate(), created_by_id=user.id)
        # If the student's term invoice already exists, the bed fee goes onto it now.
        from fees.models import Invoice
        inv = Invoice.objects.filter(student=student, term=term).first()
        if inv is not None:
            charge_allocation(a, inv)
    return a


def charge_allocation(allocation, invoice):
    """Adds this bed's fee to the invoice, once, and posts it to the books. Does nothing if the residence has no fee."""
    amount = Decimal(allocation.bed.room.residence.fee_per_period or 0)
    if amount <= 0 or AccommodationCharge.objects.filter(allocation=allocation).exists():
        return None
    from fees.models import InvoiceLine
    with transaction.atomic():
        ensure_chart()
        InvoiceLine.objects.create(invoice=invoice, description=f"Accommodation: {allocation.bed.room.residence.name}", amount=amount, account_code=ACCOM_INCOME, kind="OPTIONAL")
        invoice.total = sum((l.amount for l in InvoiceLine.objects.filter(invoice=invoice)), Decimal("0"))
        invoice.save(update_fields=["total"])
        AccommodationCharge.objects.create(allocation=allocation, invoice=invoice, amount=amount)
        ledger.post("INVOICE", f"ACCOM:{allocation.id}", timezone.localdate(), f"Accommodation {invoice.number}",
                    [(RECEIVABLE, amount, 0, "Bed fee"), (ACCOM_INCOME, 0, amount, "Bed fee")])
    return amount


def charge_for_invoice(invoice):
    """Called when a term invoice is generated: adds the bed fees of this student's active allocations."""
    for a in Allocation.objects.filter(student=invoice.student, term=invoice.term, ended=False).select_related("bed__room__residence"):
        charge_allocation(a, invoice)


def end(allocation, user, day=None):
    if not can_manage(user, allocation.bed.room.residence):
        raise PermissionDenied("Only the head teacher, the admin, or this residence's warden ends a bed allocation.")
    if allocation.ended:
        raise ValidationError({"detail": "This allocation has already ended."})
    allocation.ended = True
    allocation.end_date = day or timezone.localdate()
    allocation.save()
    return allocation


def occupancy(residence, term_id=None):
    beds = Bed.objects.filter(room__residence=residence)
    total = beds.count()
    out_of_service = beds.filter(status=Bed.Status.OUT_OF_SERVICE).count()
    occupied = 0
    if term_id:
        occupied = Allocation.objects.filter(bed__room__residence=residence, term_id=term_id, ended=False).count()
    return {"beds": total, "outOfService": out_of_service, "occupied": occupied, "free": max(total - out_of_service - occupied, 0)}


# ---------- night roll call and exeats ----------
from accommodation.models import Exeat, RollCall, RollChange, RollMark  # noqa: E402
from schoolsetup.models import SchoolProfile  # noqa: E402


def exeats_enabled():
    p, _ = SchoolProfile.objects.get_or_create()
    return p.school_type == SchoolProfile.Type.JUNIOR_SCHOOL


def boarders(residence):
    return Allocation.objects.filter(bed__room__residence=residence, ended=False).select_related("student")


def covering_exeat(student, day):
    return Exeat.objects.filter(student=student, status__in=["APPROVED", "OUT"], out_date__lte=day, return_date__gte=day).first()


def take_roll(residence, day, items, user):
    if not can_manage(user, residence):
        raise PermissionDenied("Only this residence's warden, the head teacher or the admin takes the roll.")
    people = {str(a.student_id): a.student for a in boarders(residence)}
    with transaction.atomic():
        roll, _ = RollCall.objects.get_or_create(residence=residence, date=day, defaults={"marked_by_id": user.id})
        for it in items:
            sid, status = str(it.get("student_id") or ""), str(it.get("status") or "")
            if sid not in people:
                raise ValidationError({"marks": "A student in this list does not board in this residence."})
            if status not in RollMark.Status.values:
                raise ValidationError({"marks": "Status must be IN, OUT, INFIRMARY or ABSENT."})
            student = people[sid]
            ex = covering_exeat(student, day)
            if status == "OUT":
                if not ex:
                    raise ValidationError({"marks": f"{student.first_name} needs an approved exeat before going out."})
                if ex.status == "APPROVED":
                    ex.status, ex.signed_out_at = "OUT", timezone.now()
                    ex.save()
            elif ex and ex.status == "OUT" and status == "IN":
                ex.status, ex.returned_at = "RETURNED", timezone.now()
                ex.returned_late = timezone.localdate() > ex.return_date
                ex.save()
            note = str(it.get("note") or "")[:200]
            mark = RollMark.objects.filter(roll=roll, student=student).first()
            if mark is None:
                RollMark.objects.create(roll=roll, student=student, status=status, note=note)
            elif mark.status != status:
                RollChange.objects.create(mark=mark, old_status=mark.status, new_status=status, changed_by_id=user.id)
                mark.status, mark.note = status, note
                mark.save()
        roll.marked_by_id = user.id
        roll.save()
    return roll


def request_exeat(student, out_date, return_date, reason, user):
    if not exeats_enabled():
        raise ValidationError({"detail": "Exeats are used in junior schools only. This school's type does not use them."})
    alloc = Allocation.objects.filter(student=student, ended=False).select_related("bed__room__residence").first()
    if alloc is None:
        raise ValidationError({"student": "Only boarders take exeats. This student has no bed."})
    if not can_manage(user, alloc.bed.room.residence):
        raise PermissionDenied("The warden of this residence records exeats.")
    if return_date < out_date:
        raise ValidationError({"dates": "The return date cannot be before the leaving date."})
    if Exeat.objects.filter(student=student, status__in=["REQUESTED", "APPROVED", "OUT"], out_date__lte=return_date, return_date__gte=out_date).exists():
        raise ValidationError({"dates": "This student already has an exeat for part of those dates."})
    return Exeat.objects.create(student=student, residence=alloc.bed.room.residence, out_date=out_date, return_date=return_date,
                                reason=reason[:300], requested_by_id=user.id)


def decide_exeat(ex, action, user):
    if not can_manage(user, ex.residence):
        raise PermissionDenied("The warden of this residence approves exeats.")
    if ex.status != "REQUESTED":
        raise ValidationError({"detail": "Only a requested exeat can be decided."})
    ex.status = "APPROVED" if action == "APPROVE" else "REJECTED"
    ex.decided_by_id, ex.decided_at = user.id, timezone.now()
    ex.save()
    return ex


def exeat_step(ex, action, user):
    if not can_manage(user, ex.residence):
        raise PermissionDenied("Only this residence's warden records exeat movements.")
    if action == "sign_out":
        if ex.status != "APPROVED":
            raise ValidationError({"detail": "Only an approved exeat can be signed out."})
        ex.status, ex.signed_out_at = "OUT", timezone.now()
    elif action == "return":
        if ex.status != "OUT":
            raise ValidationError({"detail": "Only a student who is out can be signed back in."})
        ex.status, ex.returned_at = "RETURNED", timezone.now()
        ex.returned_late = timezone.localdate() > ex.return_date
    elif action == "cancel":
        if ex.status not in ("REQUESTED", "APPROVED"):
            raise ValidationError({"detail": "Only a requested or approved exeat can be cancelled."})
        ex.status = "CANCELLED"
    else:
        raise ValidationError({"action": "Use sign_out, return or cancel."})
    ex.save()
    return ex

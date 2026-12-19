from rest_framework.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accommodation.models import Allocation

from .models import Entry, Note


def boarder_warden_id(student):
    a = Allocation.objects.filter(student=student, ended=False).select_related("bed__room__residence").first()
    return str(a.bed.room.residence.warden_id) if a and a.bed.room.residence.warden_id else None


def can_treat(user, student):
    """Clinical access: the admin, the head teacher, and the warden of the residence where the student boards."""
    if user.role in ("ADMIN", "HEADMASTER"):
        return True
    return user.role == "TEACHER" and boarder_warden_id(student) == str(user.id)


def admit(student, user, day=None):
    if not can_treat(user, student):
        raise PermissionDenied("Sick-bay entries are made by the head teacher, the admin, or the boarding warden.")
    if Entry.objects.filter(student=student, discharged_on__isnull=True).exists():
        raise ValidationError({"student": "This student is already in the sick bay."})
    return Entry.objects.create(student=student, admitted_on=day or timezone.localdate(), admitted_by_id=user.id)


def add_note(entry, user, text):
    if not can_treat(user, entry.student):
        raise PermissionDenied("Clinical notes are visible only to the head teacher, the admin and the boarding warden.")
    text = (text or "").strip()
    if not text:
        raise ValidationError({"text": "Write the note."})
    return Note.objects.create(entry=entry, text=text[:4000], written_by_id=user.id)


def discharge(entry, user, day=None):
    if not can_treat(user, entry.student):
        raise PermissionDenied("Only clinical staff discharge a student from the sick bay.")
    if entry.discharged_on:
        raise ValidationError({"detail": "This student has already been discharged."})
    entry.discharged_on = day or timezone.localdate()
    entry.discharged_by_id = user.id
    entry.save()
    return entry

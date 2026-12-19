from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from academics.models import ClassSubjectTeacher
from tenancy.context import get_current_tenant_id

from .models import DEFAULT_OFFENCES, OffenceType


def ensure_offence_types():
    for name, sev in DEFAULT_OFFENCES:
        OffenceType.objects.get_or_create(name=name, defaults={"severity": sev})


def can_record(user, school_class):
    """Admin, head teacher, the class teacher, or a teacher who teaches this class may record an offence."""
    if user.role in ("ADMIN", "HEADMASTER"):
        return True
    if str(school_class.class_teacher_id) == str(user.id):
        return True
    return ClassSubjectTeacher.objects.filter(school_class=school_class, teacher_id=user.id).exists()


def record(student, offence_type, occurred_on, description, action_taken, user):
    if not can_record(user, student.school_class):
        raise PermissionDenied("Only staff who teach or lead this class can record an offence for its students.")
    if not offence_type.active:
        raise ValidationError({"offenceType": "That offence type is no longer in use."})
    from .models import Offence
    with transaction.atomic():
        return Offence.objects.create(student=student, offence_type=offence_type, school_class=student.school_class,
                                      occurred_on=occurred_on, description=description[:500], action_taken=action_taken[:300],
                                      recorded_by_id=user.id)

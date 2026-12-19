from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from academics.models import ClassSubjectTeacher
from students.models import Student

from .models import ClassSession, MarkChange, SessionMark

STATUSES = {"PRESENT", "ABSENT", "LATE", "EXCUSED"}


def can_mark_register(user, school_class):
    return user.role == "ADMIN" or str(school_class.class_teacher_id) == str(user.id)


def can_mark_subject(user, school_class, subject_id):
    return user.role == "ADMIN" or ClassSubjectTeacher.objects.filter(school_class=school_class, subject_id=subject_id, teacher_id=user.id).exists()


def roster(school_class):
    return list(Student.objects.filter(school_class=school_class, status="ACTIVE").order_by("last_name", "first_name"))


def save_marks(session, items, user):
    """Creates or updates marks. Only students in this class may be marked. Every status change is logged."""
    valid = {str(s.id) for s in roster(session.school_class)}
    with transaction.atomic():
        for it in items:
            sid, status = str(it.get("student_id") or ""), str(it.get("status") or "")
            if sid not in valid:
                raise ValidationError({"marks": "A student in this list is not in this class."})
            if status not in STATUSES:
                raise ValidationError({"marks": f"Status must be one of {', '.join(sorted(STATUSES))}."})
            note = str(it.get("note") or "")[:200]
            mark = SessionMark.objects.filter(session=session, student_id=sid).first()
            if mark is None:
                SessionMark.objects.create(session=session, student_id=sid, status=status, note=note)
            elif mark.status != status or mark.note != note:
                if mark.status != status:
                    MarkChange.objects.create(mark=mark, old_status=mark.status, new_status=status, changed_by_id=user.id)
                mark.status, mark.note = status, note
                mark.save()
        session.marked_by_id = user.id
        session.save()
    return session


def get_or_create_session(school_class, day, kind, subject_id, user):
    if kind == ClassSession.Kind.REGISTER:
        if not can_mark_register(user, school_class):
            raise PermissionDenied("Only the class teacher of this class marks the register.")
        s, _ = ClassSession.objects.get_or_create(school_class=school_class, date=day, kind=kind, defaults={"marked_by_id": user.id})
    else:
        if not subject_id:
            raise ValidationError({"subject": "Choose the subject for this period."})
        if not can_mark_subject(user, school_class, subject_id):
            raise PermissionDenied("Only the subject teacher of this class and subject marks this period.")
        s, _ = ClassSession.objects.get_or_create(school_class=school_class, date=day, kind=kind, subject_id=subject_id, defaults={"marked_by_id": user.id})
    return s


def effective_end(term):
    """The end of the period we report on: the term end, or today if later (so today\'s register is always counted)."""
    from django.utils import timezone
    return max(term.end_date, timezone.localdate())


def attendance_rate(student, kind=None, date_from=None, date_to=None):
    """Share of marks that count as present (PRESENT or LATE). EXCUSED is not counted against the child."""
    qs = SessionMark.objects.filter(student=student)
    if kind:
        qs = qs.filter(session__kind=kind)
    if date_from:
        qs = qs.filter(session__date__gte=date_from)
    if date_to:
        qs = qs.filter(session__date__lte=date_to)
    total = qs.exclude(status="EXCUSED").count()
    if total == 0:
        return None
    present = qs.filter(status__in=["PRESENT", "LATE"]).count()
    return round(100.0 * present / total, 1)

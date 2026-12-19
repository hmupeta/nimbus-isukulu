from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from academics.models import ClassSubjectTeacher
from fees.models import Invoice
from fees.services import annotate_paid
from students.models import Guardian, StudentGuardian, Student

from .models import Announcement, AnnouncementRecipient

BIG = {"ADMIN", "HEADMASTER"}


def allowed_audiences(user):
    if user.role in BIG:
        return list(Announcement.Audience.values)
    if user.role == "FINANCE":
        return ["UNPAID_FEES"]
    if user.role == "TEACHER":
        return ["CLASS"]          # only for classes they lead, checked on send
    return []


def _parent_users_for_students(student_ids):
    gids = StudentGuardian.objects.filter(student_id__in=student_ids).values_list("guardian_id", flat=True)
    return set(Guardian.objects.filter(id__in=gids, user__isnull=False, user__is_enabled=True).values_list("user_id", flat=True))


def resolve(audience, school_class=None):
    """The set of user ids an audience reaches, computed now and stored with the announcement."""
    if audience == "EVERYONE":
        return set(User.objects.filter(is_enabled=True).values_list("id", flat=True))
    if audience == "ALL_STAFF":
        return set(User.objects.filter(is_enabled=True).exclude(role="PARENT").values_list("id", flat=True))
    if audience == "ALL_PARENTS":
        return set(User.objects.filter(is_enabled=True, role="PARENT").values_list("id", flat=True))
    if audience == "ALL_STUDENTS":
        return _parent_users_for_students(Student.objects.filter(status="ACTIVE").values_list("id", flat=True))
    if audience == "CLASS":
        sids = Student.objects.filter(school_class=school_class, status="ACTIVE").values_list("id", flat=True)
        ids = _parent_users_for_students(sids)
        if school_class.class_teacher_id:
            ids.add(school_class.class_teacher_id)
        ids |= set(ClassSubjectTeacher.objects.filter(school_class=school_class).values_list("teacher_id", flat=True))
        return ids
    if audience == "UNPAID_FEES":
        owing = [i.student_id for i in annotate_paid(Invoice.objects.all()) if i.total - i.paid > 0]
        return _parent_users_for_students(owing)
    raise ValidationError({"audience": "Unknown audience."})


def send(user, title, body, audience, school_class=None):
    allowed = allowed_audiences(user)
    if audience not in allowed:
        raise PermissionDenied("You are not allowed to send to that audience.")
    if audience == "CLASS":
        if school_class is None:
            raise ValidationError({"classId": "Choose the class."})
        if user.role == "TEACHER" and str(school_class.class_teacher_id) != str(user.id):
            raise PermissionDenied("You can only address the class you lead.")
    if not title.strip() or not body.strip():
        raise ValidationError({"detail": "Give the announcement a title and a message."})
    recipients = resolve(audience, school_class)
    if not recipients:
        raise ValidationError({"detail": "No one matches that audience yet."})
    with transaction.atomic():
        a = Announcement.objects.create(title=title.strip()[:150], body=body.strip(), audience=audience, school_class=school_class,
                                        author_id=user.id, author_role=user.role, recipient_count=len(recipients))
        AnnouncementRecipient.objects.bulk_create([AnnouncementRecipient(tenant_id=a.tenant_id, announcement=a, user_id=uid) for uid in recipients])
    return a


def visible_to(user):
    """Announcements this person may read: those sent to them, and those they wrote."""
    from django.db.models import Q
    return Announcement.objects.filter(Q(recipients__user_id=user.id) | Q(author_id=user.id)).distinct().order_by("-created_at")

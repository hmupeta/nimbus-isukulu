import datetime

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from students.models import Guardian, Student, StudentGuardian

from .models import Application, Stage

STAFF = ("ADMIN", "HEADMASTER")
FLOW = {  # the only moves allowed, from -> to
    "APPLIED": {"SCREENED", "REJECTED"},
    "SCREENED": {"OFFERED", "REJECTED"},
    "OFFERED": {"ACCEPTED", "DECLINED"},
}


def next_application_no():
    year = timezone.localdate().year
    n = Application.objects.filter(submitted_at__year=year).count() + 1
    while Application.objects.filter(application_no=f"APP-{year}-{n:04d}").exists():
        n += 1
    return f"APP-{year}-{n:04d}"


def submit(data):
    """Public submission. Needs the applicant's name and a way to reach the guardian."""
    for k in ("first_name", "last_name", "guardian_first_name", "guardian_last_name"):
        if not str(data.get(k) or "").strip():
            raise ValidationError({k: "This is required."})
    if not (str(data.get("guardian_phone") or "").strip() or str(data.get("guardian_email") or "").strip()):
        raise ValidationError({"guardian": "Give a phone number or an email address for the parent or guardian."})
    with transaction.atomic():
        app = Application.objects.create(application_no=next_application_no(), **{k: str(data.get(k) or "").strip()[:150] for k in (
            "first_name", "last_name", "gender", "previous_school", "guardian_first_name", "guardian_last_name",
            "guardian_phone", "guardian_email", "guardian_relationship")}, date_of_birth=data.get("date_of_birth") or None,
            applying_for_class_id=data.get("applying_for_class_id") or None)
        Stage.objects.create(application=app, from_status="", to_status="APPLIED", note="Application submitted online")
    return app


def move(app, to, user, note="", score=None, offer_class=None, deadline=None):
    if user.role not in STAFF:
        raise PermissionDenied("Only the head teacher or admin handles applications.")
    if to == "ACCEPTED" or to == "ENROLLED":
        pass
    allowed = FLOW.get(app.status, set())
    if to not in allowed:
        raise ValidationError({"detail": f"An application that is {app.status.lower()} cannot move to {to.lower()}."})
    if to == "SCREENED" and score is None:
        raise ValidationError({"score": "Record the screening score."})
    if to == "OFFERED":
        if offer_class is None or deadline is None:
            raise ValidationError({"detail": "An offer needs a class and a reply-by date."})
        app.offer_class, app.offer_deadline = offer_class, deadline
    if to == "SCREENED":
        app.screening_score, app.screening_notes = score, note
    with transaction.atomic():
        frm = app.status
        app.status = to
        app.save()
        Stage.objects.create(application=app, from_status=frm, to_status=to, by_id=user.id, note=note[:300])
        if to == "ACCEPTED":
            enrol(app, user)
    return app


def enrol(app, user):
    """Accepting creates the student, matches or creates the guardian, links them, and records enrolment."""
    if app.status != "ACCEPTED" or app.enrolled_student_id:
        raise ValidationError({"detail": "Only an accepted application can be enrolled, once."})
    year = timezone.localdate().year
    n = Student.objects.filter(admission_no__startswith=f"ADM{year}-").count() + 1
    adm = f"ADM{year}-{n:04d}"
    while Student.objects.filter(admission_no=adm).exists():
        n += 1
        adm = f"ADM{year}-{n:04d}"
    st = Student.objects.create(admission_no=adm, first_name=app.first_name, last_name=app.last_name, gender=app.gender,
                                date_of_birth=app.date_of_birth, school_class_id=app.offer_class_id, status="ACTIVE")
    g = None
    if app.guardian_phone:
        g = Guardian.objects.filter(phone=app.guardian_phone).first()
    if g is None:
        g = Guardian.objects.create(first_name=app.guardian_first_name, last_name=app.guardian_last_name,
                                    phone=app.guardian_phone, email=app.guardian_email, whatsapp_number=app.guardian_phone)
    StudentGuardian.objects.create(student=st, guardian=g, relationship=app.guardian_relationship or "Parent", is_primary=True)
    app.enrolled_student = st
    app.status = "ENROLLED"
    app.save()
    Stage.objects.create(application=app, from_status="ACCEPTED", to_status="ENROLLED", by_id=user.id,
                         note=f"Enrolled as {adm} in {st.school_class.name if st.school_class_id else 'no class'}")
    return st

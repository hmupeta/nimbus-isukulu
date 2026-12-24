import datetime
from collections import OrderedDict
from decimal import Decimal, InvalidOperation

from django.db.models import Avg
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import AssignmentScore, ClassAssignment, ClassSubjectTeacher, Subject, SubjectResult
from accounts.models import User
from accounts.permissions import only
from portal.views import children_of
from students.models import SchoolClass, Student, Term
from tenancy.viewsets import get_param, parse_uuid

from academics.weekly import week_confirmed
from . import service
from .models import ClassSession, SessionMark, StaffAttendance

STAFF_ROLES = ("ADMIN", "HEADMASTER", "TEACHER", "FINANCE")


def parse_day(v):
    try:
        return datetime.date.fromisoformat(str(v))
    except (TypeError, ValueError):
        raise ValidationError({"date": "Use the format YYYY-MM-DD."})


def session_payload(session, cls):
    marks = {str(m.student_id): m for m in SessionMark.objects.filter(session=session)} if session else {}
    rows = []
    for st in service.roster(cls):
        m = marks.get(str(st.id))
        rows.append({"studentId": str(st.id), "name": f"{st.first_name} {st.last_name}", "admissionNo": st.admission_no,
                     "status": m.status if m else None, "note": m.note if m else ""})
    return {"sessionId": str(session.id) if session else None, "classId": str(cls.id), "className": cls.name,
            "kind": session.kind if session else None, "date": session.date if session else None, "rows": rows,
            "markedBy": session.marked_by.full_name if session and session.marked_by_id else None}


class RegisterView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def _cls(self, request):
        c = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        if c is None:
            raise NotFound("Class not found.")
        return c

    def get(self, request):
        cls, day = self._cls(request), parse_day(get_param(request, "date"))
        if request.user.role == "TEACHER" and not service.can_mark_register(request.user, cls) and not ClassSubjectTeacher.objects.filter(school_class=cls, teacher_id=request.user.id).exists():
            raise PermissionDenied("You do not teach or lead this class.")
        s = ClassSession.objects.filter(school_class=cls, date=day, kind="REGISTER").first()
        return Response(session_payload(s, cls))

    def post(self, request):
        cls, day = self._cls(request), parse_day(request.data.get("date"))
        session = service.get_or_create_session(cls, day, "REGISTER", None, request.user)
        service.save_marks(session, request.data.get("marks") or [], request.user)
        return Response(session_payload(session, cls))


class SubjectAttendanceView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        cls = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        if cls is None:
            raise NotFound()
        subj = parse_uuid(get_param(request, "subject_id"), "subjectId")
        day = parse_day(get_param(request, "date"))
        s = ClassSession.objects.filter(school_class=cls, date=day, kind="SUBJECT", subject_id=subj).first()
        return Response({**session_payload(s, cls), "subjectId": str(subj)})

    def post(self, request):
        cls = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        if cls is None:
            raise NotFound()
        subj = parse_uuid(get_param(request, "subject_id"), "subjectId")
        session = service.get_or_create_session(cls, parse_day(request.data.get("date")), "SUBJECT", subj, request.user)
        service.save_marks(session, request.data.get("marks") or [], request.user)
        return Response({**session_payload(session, cls), "subjectId": str(subj)})


class StaffAttendanceView(APIView):
    """Teachers' and staff attendance, kept by the head teacher or admin."""
    permission_classes = [only("ADMIN", "HEADMASTER")]

    def get(self, request):
        day = parse_day(get_param(request, "date"))
        marks = {str(a.user_id): a for a in StaffAttendance.objects.filter(date=day)}
        return Response([{"userId": str(u.id), "name": u.full_name, "role": u.role,
                          "status": marks[str(u.id)].status if str(u.id) in marks else None}
                         for u in User.objects.filter(is_enabled=True).exclude(role="PARENT").order_by("full_name")])

    def post(self, request):
        day = parse_day(request.data.get("date"))
        valid = {str(u.id) for u in User.objects.filter(is_enabled=True).exclude(role="PARENT")}
        for it in request.data.get("marks") or []:
            uid, status = str(it.get("user_id") or ""), str(it.get("status") or "")
            if uid not in valid:
                raise ValidationError({"marks": "That person is not a staff member of this school."})
            if status not in StaffAttendance.Status.values:
                raise ValidationError({"marks": "Status must be PRESENT, ABSENT, LATE or ON_LEAVE."})
            StaffAttendance.objects.update_or_create(user_id=uid, date=day, defaults={"status": status, "marked_by_id": request.user.id})
        return self.get(request)


# ---------- assignments ----------
def assignment_payload(a, with_scores=False):
    out = {"id": str(a.id), "classId": str(a.school_class_id), "subjectId": str(a.subject_id), "subjectName": a.subject.name,
           "termId": str(a.term_id), "title": a.title, "weekStart": a.week_start, "dueOn": a.due_on, "maxScore": float(a.max_score)}
    if with_scores:
        scores = {str(s.student_id): s for s in a.scores.all()}
        out["rows"] = [{"studentId": str(st.id), "name": f"{st.first_name} {st.last_name}",
                        "score": float(scores[str(st.id)].score) if str(st.id) in scores and scores[str(st.id)].score is not None else None,
                        "comment": scores[str(st.id)].comment if str(st.id) in scores else ""}
                       for st in service.roster(a.school_class)]
    return out


class AssignmentsView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        qs = ClassAssignment.objects.select_related("subject")
        if get_param(request, "class_id"):
            qs = qs.filter(school_class_id=parse_uuid(get_param(request, "class_id"), "classId"))
        if get_param(request, "subject_id"):
            qs = qs.filter(subject_id=parse_uuid(get_param(request, "subject_id"), "subjectId"))
        if get_param(request, "term_id"):
            qs = qs.filter(term_id=parse_uuid(get_param(request, "term_id"), "termId"))
        return Response([assignment_payload(a) for a in qs.order_by("-week_start", "title")])

    def post(self, request):
        d = request.data
        cls = SchoolClass.objects.filter(id=parse_uuid(d.get("class_id"), "classId")).first()
        subj = Subject.objects.filter(id=parse_uuid(d.get("subject_id"), "subjectId")).first()
        term = Term.objects.filter(id=parse_uuid(d.get("term_id"), "termId")).first()
        if not (cls and subj and term):
            raise ValidationError({"detail": "Choose the class, subject and term."})
        if not service.can_mark_subject(request.user, cls, subj.id):
            raise PermissionDenied("Only the subject teacher of this class sets its assignments.")
        title = str(d.get("title") or "").strip()
        if not title:
            raise ValidationError({"title": "Give the assignment a title."})
        try:
            mx = Decimal(str(d.get("max_score") or 10))
            if mx <= 0 or mx > 1000:
                raise InvalidOperation
        except InvalidOperation:
            raise ValidationError({"maxScore": "The maximum score must be a positive number."})
        if week_confirmed(cls.id, parse_day(d.get("week_start"))):
            raise ValidationError({"detail": "This week was confirmed by the class teacher and can no longer be changed."})
        a = ClassAssignment.objects.create(school_class=cls, subject=subj, term=term, title=title[:150], week_start=parse_day(d.get("week_start")),
                                           due_on=parse_day(d["due_on"]) if d.get("due_on") else None, max_score=mx, created_by=None)
        return Response(assignment_payload(a, True), status=201)


class AssignmentDetailView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request, pk):
        a = ClassAssignment.objects.select_related("subject", "school_class").filter(id=pk).first()
        if a is None:
            raise NotFound()
        return Response(assignment_payload(a, True))


class AssignmentScoresView(APIView):
    permission_classes = [only("ADMIN", "TEACHER")]

    def put(self, request, pk):
        a = ClassAssignment.objects.select_related("school_class").filter(id=pk).first()
        if a is None:
            raise NotFound()
        if week_confirmed(a.school_class_id, a.week_start):
            raise ValidationError({"detail": "This week was confirmed by the class teacher and can no longer be changed."})
        if not service.can_mark_subject(request.user, a.school_class, a.subject_id):
            raise PermissionDenied("Only the subject teacher of this class marks its assignments.")
        valid = {str(s.id) for s in service.roster(a.school_class)}
        for it in request.data.get("scores") or []:
            sid = str(it.get("student_id") or "")
            if sid not in valid:
                raise ValidationError({"scores": "A student in this list is not in this class."})
            raw = it.get("score")
            if raw in (None, ""):
                score = None
            else:
                try:
                    score = Decimal(str(raw))
                except InvalidOperation:
                    raise ValidationError({"scores": "Scores must be numbers."})
                if score < 0 or score > a.max_score:
                    raise ValidationError({"scores": f"Scores must be between 0 and {a.max_score}."})
            AssignmentScore.objects.update_or_create(assignment=a, student_id=sid, defaults={"score": score, "comment": str(it.get("comment") or "")[:200]})
        return Response(assignment_payload(a, True))


# ---------- performance insight: head teacher and class teacher ----------
def class_insight(cls, term):
    students = service.roster(cls)
    assignments = list(ClassAssignment.objects.filter(school_class=cls, term=term))
    subjects = {}
    rows = []
    for st in students:
        att = service.attendance_rate(st, kind="REGISTER", date_from=term.start_date, date_to=service.effective_end(term))
        ass = [float(s.score) / float(a.max_score) * 100 for a in assignments for s in a.scores.filter(student=st) if s.score is not None]
        ass_pct = round(sum(ass) / len(ass), 1) if ass else None
        res = list(SubjectResult.objects.filter(student=st, term=term).select_related("subject"))
        res_pct = round(sum(float(r.score) for r in res if r.score is not None) / max(1, len([r for r in res if r.score is not None])), 1) if res else None
        for r in res:
            if r.score is not None:
                subjects.setdefault(r.subject.name, []).append(float(r.score))
        parts = [p for p in (att, ass_pct, res_pct) if p is not None]
        composite = round(sum(parts) / len(parts), 1) if parts else None
        flags = []
        if att is not None and att < 75: flags.append("attendance below 75%")
        if composite is not None and composite < 50: flags.append("overall below 50%")
        rows.append({"studentId": str(st.id), "name": f"{st.first_name} {st.last_name}", "attendancePct": att,
                     "assignmentPct": ass_pct, "resultPct": res_pct, "overall": composite, "flags": flags})
    ranked = sorted([r for r in rows if r["overall"] is not None], key=lambda r: r["overall"], reverse=True)
    return {
        "className": cls.name, "termName": term.name, "studentCount": len(students),
        "assignmentCount": len(assignments),
        "subjectAverages": {k: round(sum(v) / len(v), 1) for k, v in sorted(subjects.items())},
        "best": ranked[:3], "needsAttention": list(reversed(ranked[-3:])) if len(ranked) >= 3 else list(reversed(ranked)),
        "all": rows,
    }


class ClassInsightView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        cls = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        term = Term.objects.filter(id=parse_uuid(get_param(request, "term_id"), "termId")).first()
        if cls is None or term is None:
            raise NotFound()
        if request.user.role == "TEACHER" and str(cls.class_teacher_id) != str(request.user.id):
            raise PermissionDenied("Performance insight is for the class teacher, the head teacher and the admin.")
        return Response(class_insight(cls, term))


# ---------- parents: a child's attendance, for charts ----------
class ChildAttendanceView(APIView):
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        marks = SessionMark.objects.filter(student=child).select_related("session", "session__subject").order_by("session__date")
        weeks = OrderedDict()
        for m in marks.filter(session__kind="REGISTER"):
            wk = (m.session.date - datetime.timedelta(days=m.session.date.weekday())).isoformat()
            w = weeks.setdefault(wk, {"present": 0, "total": 0})
            if m.status != "EXCUSED":
                w["total"] += 1
                w["present"] += m.status in ("PRESENT", "LATE")
        return Response({
            "registerRate": service.attendance_rate(child, kind="REGISTER"),
            "periodRate": service.attendance_rate(child, kind="SUBJECT"),
            "weekly": [{"weekStart": k, "presentPct": round(100.0 * v["present"] / v["total"], 1) if v["total"] else None} for k, v in weeks.items()],
            "counts": {s: marks.filter(status=s).count() for s in ("PRESENT", "ABSENT", "LATE", "EXCUSED")},
            "recent": [{"date": m.session.date, "kind": m.session.kind, "subject": m.session.subject.name if m.session.subject_id else "Register",
                        "status": m.status, "note": m.note} for m in marks.order_by("-session__date")[:40]],
        })

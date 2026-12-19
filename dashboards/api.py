from datetime import timedelta

from django.db.models import Avg
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import ClassAssignment
from accounts.permissions import only
from attendance import service as att
from attendance.api import class_insight
from attendance.models import ClassSession, SessionMark, StaffAttendance
from academics.models import AssignmentScore, ClassSubjectTeacher, Subject, SubjectResult
from accounts.models import User
from rest_framework.exceptions import PermissionDenied
from students.models import Student
from conduct.models import Offence
from students.models import SchoolClass, Term
from tenancy.viewsets import get_param, parse_uuid


def class_row(c, term):
    students = list(Student.objects.filter(school_class=c, status="ACTIVE"))
    rates = [r for r in (att.attendance_rate(s, kind="REGISTER", date_from=term.start_date, date_to=att.effective_end(term)) for s in students) if r is not None]
    scores = []
    assignments = ClassAssignment.objects.filter(school_class=c, term=term)
    for a in assignments:
        for sc in a.scores.exclude(score=None):
            scores.append(float(sc.score) / float(a.max_score) * 100)
    offences = Offence.objects.filter(school_class=c, voided_at__isnull=True, occurred_on__gte=term.start_date, occurred_on__lte=att.effective_end(term))
    return {"classId": str(c.id), "className": c.name, "students": len(students),
            "attendancePct": round(sum(rates) / len(rates), 1) if rates else None,
            "assignmentPct": round(sum(scores) / len(scores), 1) if scores else None,
            "offences": offences.count(),
            "seriousOffences": offences.filter(offence_type__severity="SERIOUS").count()}


class ReportsView(APIView):
    """Head teacher and admin see the whole school. A class teacher sees only the classes she leads."""
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        term = Term.objects.filter(id=parse_uuid(get_param(request, "term_id"), "termId")).first() if get_param(request, "term_id") else \
            (Term.objects.filter(is_current=True).first() or Term.objects.order_by("-start_date").first())
        if term is None:
            raise NotFound("No term exists yet.")
        if request.user.role == "TEACHER":
            classes = SchoolClass.objects.filter(class_teacher_id=request.user.id).order_by("name")
            if not classes.exists():
                raise PermissionDenied("You do not lead a class, so there is no class report for you.")
        else:
            classes = SchoolClass.objects.order_by("name")
        rows = [class_row(c, term) for c in classes]
        offs = Offence.objects.filter(school_class__in=classes, voided_at__isnull=True, occurred_on__gte=term.start_date, occurred_on__lte=att.effective_end(term))
        by_type = {}
        for o in offs.select_related("offence_type"):
            k = (o.offence_type.name, o.offence_type.severity)
            by_type[k] = by_type.get(k, 0) + 1
        return Response({
            "term": {"id": str(term.id), "name": term.name, "start": term.start_date, "end": att.effective_end(term)},
            "scope": "school" if request.user.role != "TEACHER" else "own_classes",
            "classes": rows,
            "offencesByClass": [{"className": r["className"], "offences": r["offences"]} for r in rows],
            "offencesByType": [{"offence": k[0], "severity": k[1], "count": v} for k, v in sorted(by_type.items(), key=lambda x: -x[1])],
            "totals": {"offences": offs.count(), "students": sum(r["students"] for r in rows)},
        })


# ---------- analytics: headmaster and class teacher dashboards ----------
def pct(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def rate(marks):
    total = marks.exclude(status="EXCUSED").count()
    if not total:
        return None
    return round(100.0 * marks.filter(status__in=["PRESENT", "LATE"]).count() / total, 1)


def weekly(marks):
    buckets = {}
    for day, status in marks.values_list("session__date", "status"):
        wk = (day - timedelta(days=day.weekday())).isoformat()
        b = buckets.setdefault(wk, [0, 0])
        if status != "EXCUSED":
            b[1] += 1
            b[0] += status in ("PRESENT", "LATE")
    return [{"weekStart": k, "pct": round(100.0 * p / t, 1) if t else None} for k, (p, t) in sorted(buckets.items())]


def assignment_pct(scores):
    vals = [float(s.score) / float(s.assignment.max_score) * 100 for s in scores.select_related("assignment") if s.score is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def term_for(request):
    raw = get_param(request, "term_id")
    t = Term.objects.filter(id=parse_uuid(raw, "termId")).first() if raw else (Term.objects.filter(is_current=True).first() or Term.objects.order_by("-start_date").first())
    if t is None:
        raise NotFound("No term exists yet.")
    return t


class HeadDashboardView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER")]

    def get(self, request):
        term = term_for(request)
        end = att.effective_end(term)
        today = timezone.localdate()
        classes = list(SchoolClass.objects.select_related("class_teacher").order_by("name"))
        reg_today = {str(s.school_class_id): s for s in ClassSession.objects.filter(kind="REGISTER", date=today).select_related("marked_by")}
        marks_today = SessionMark.objects.filter(session__kind="REGISTER", session__date=today)
        marks_term = SessionMark.objects.filter(session__kind="REGISTER", session__date__gte=term.start_date, session__date__lte=end)
        subj_marks = SessionMark.objects.filter(session__kind="SUBJECT", session__date__gte=term.start_date, session__date__lte=end)
        results = SubjectResult.objects.filter(term=term).exclude(score=None)
        off = Offence.objects.filter(voided_at__isnull=True, occurred_on__gte=term.start_date, occurred_on__lte=end)
        by_class = []
        for c in classes:
            s = reg_today.get(str(c.id))
            cres = results.filter(student__school_class=c)
            by_class.append({
                "classId": str(c.id), "className": c.name,
                "students": Student.objects.filter(school_class=c, status="ACTIVE").count(),
                "markedToday": s is not None, "markedBy": s.marked_by.full_name if s and s.marked_by_id else None,
                "todayPct": rate(marks_today.filter(session__school_class=c)),
                "termAttendancePct": rate(marks_term.filter(session__school_class=c)),
                "resultsPct": round(float(cres.aggregate(a=Avg("score"))["a"]), 1) if cres.exists() else None,
                "assignmentPct": assignment_pct(AssignmentScore.objects.filter(assignment__school_class=c, assignment__term=term)),
                "offences": off.filter(school_class=c).count(),
                "seriousOffences": off.filter(school_class=c, offence_type__severity="SERIOUS").count(),
            })
        subjects = []
        for sub in Subject.objects.order_by("name"):
            r = results.filter(subject=sub)
            subjects.append({"subject": sub.name, "attendancePct": rate(subj_marks.filter(session__subject=sub)),
                             "resultsPct": round(float(r.aggregate(a=Avg("score"))["a"]), 1) if r.exists() else None})
        types = {}
        for o in off.select_related("offence_type"):
            k = o.offence_type.name
            types[k] = types.get(k, 0) + 1
        staff_total = User.objects.filter(is_enabled=True).exclude(role="PARENT").count()
        staff_today = StaffAttendance.objects.filter(date=today)
        staff_counts = [{"label": s, "value": staff_today.filter(status=s).count()} for s in ["PRESENT", "LATE", "ABSENT", "ON_LEAVE"]]
        staff_counts.append({"label": "Not marked", "value": max(staff_total - staff_today.count(), 0)})
        everyone = []
        for c in classes:
            for row in class_insight(c, term)["all"]:
                everyone.append({**row, "className": c.name})
        ranked = sorted([r for r in everyone if r["overall"] is not None], key=lambda r: r["overall"], reverse=True)
        return Response({
            "term": {"id": str(term.id), "name": term.name}, "today": today,
            "kpis": {"attendanceToday": rate(marks_today), "registersMarked": len(reg_today), "classes": len(classes),
                     "attendanceTerm": rate(marks_term), "students": Student.objects.filter(status="ACTIVE").count(),
                     "staffPresentToday": staff_today.filter(status__in=["PRESENT", "LATE"]).count(), "staffTotal": staff_total,
                     "offencesTerm": off.count()},
            "trend": weekly(marks_term), "classes": by_class, "subjects": subjects,
            "offencesByType": [{"label": k, "value": v} for k, v in sorted(types.items(), key=lambda x: -x[1])],
            "staffToday": staff_counts, "top": ranked[:5], "needsAttention": list(reversed(ranked[-5:])),
        })


class ClassDashboardView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        term = term_for(request)
        end = att.effective_end(term)
        today = timezone.localdate()
        raw = get_param(request, "class_id")
        cls = SchoolClass.objects.filter(id=parse_uuid(raw, "classId")).first() if raw else SchoolClass.objects.filter(class_teacher_id=request.user.id).first()
        if cls is None:
            raise NotFound("No class to show.")
        if request.user.role == "TEACHER" and str(cls.class_teacher_id) != str(request.user.id):
            raise PermissionDenied("This dashboard is for the class teacher of this class.")
        s = ClassSession.objects.filter(school_class=cls, kind="REGISTER", date=today).select_related("marked_by").first()
        status_by = {str(m.student_id): m.status for m in SessionMark.objects.filter(session=s)} if s else {}
        roster = [{"studentId": str(st.id), "name": f"{st.first_name} {st.last_name}", "status": status_by.get(str(st.id))}
                  for st in Student.objects.filter(school_class=cls, status="ACTIVE").order_by("last_name", "first_name")]
        rm = SessionMark.objects.filter(session__kind="REGISTER", session__school_class=cls, session__date__gte=term.start_date, session__date__lte=end)
        sm = SessionMark.objects.filter(session__kind="SUBJECT", session__school_class=cls, session__date__gte=term.start_date, session__date__lte=end)
        subj_names = ClassSubjectTeacher.objects.filter(school_class=cls).values_list("subject__name", flat=True).distinct()
        subjects = [{"subject": n, "pct": rate(sm.filter(session__subject__name=n))} for n in sorted(subj_names)]
        assignments = [{"label": a.week_start.isoformat(), "title": a.title, "pct": assignment_pct(AssignmentScore.objects.filter(assignment=a))}
                       for a in ClassAssignment.objects.filter(school_class=cls, term=term).order_by("week_start")]
        ins = class_insight(cls, term)
        off = Offence.objects.filter(school_class=cls, voided_at__isnull=True, occurred_on__gte=term.start_date, occurred_on__lte=end)
        types = {}
        for o in off.select_related("offence_type"):
            types[o.offence_type.name] = types.get(o.offence_type.name, 0) + 1
        counts = {k: sum(1 for r in roster if r["status"] == k) for k in ["PRESENT", "LATE", "ABSENT", "EXCUSED"]}
        return Response({
            "className": cls.name, "term": {"id": str(term.id), "name": term.name}, "today": today,
            "registerToday": {"marked": s is not None, "markedBy": s.marked_by.full_name if s and s.marked_by_id else None,
                              "pct": rate(SessionMark.objects.filter(session=s)) if s else None, "counts": counts},
            "roster": roster,
            "kpis": {"students": len(roster), "termAttendance": rate(rm), "offences": off.count()},
            "trend": weekly(rm), "subjects": subjects, "assignments": assignments,
            "best": ins["best"], "needsAttention": ins["needsAttention"],
            "offencesByType": [{"label": k, "value": v} for k, v in types.items()],
        })


class SubjectDashboardView(APIView):
    """A subject teacher's own view: each class and subject they teach, with lesson attendance, assignments and results."""
    permission_classes = [only("TEACHER")]

    def get(self, request):
        from academics.models import ClassSubjectTeacher as CST
        term = term_for(request)
        end = att.effective_end(term)
        out = []
        for a in CST.objects.filter(teacher_id=request.user.id).select_related("school_class", "subject").order_by("school_class__name", "subject__name"):
            c, sub = a.school_class, a.subject
            sm = SessionMark.objects.filter(session__kind="SUBJECT", session__school_class=c, session__subject=sub,
                                            session__date__gte=term.start_date, session__date__lte=end)
            assigns = list(ClassAssignment.objects.filter(school_class=c, subject=sub, term=term).order_by("week_start"))
            res = SubjectResult.objects.filter(term=term, subject=sub, student__school_class=c).exclude(score=None)
            students = []
            for st in Student.objects.filter(school_class=c, status="ACTIVE").order_by("last_name", "first_name"):
                sa = rate(sm.filter(student=st))
                ap = assignment_pct(AssignmentScore.objects.filter(assignment__in=assigns, student=st))
                rs = res.filter(student=st).first()
                rp = float(rs.score) if rs else None
                parts = [p for p in (sa, ap, rp) if p is not None]
                students.append({"studentId": str(st.id), "name": f"{st.first_name} {st.last_name}", "attendancePct": sa,
                                 "assignmentPct": ap, "resultPct": rp, "overall": round(sum(parts) / len(parts), 1) if parts else None})
            ranked = sorted([s for s in students if s["overall"] is not None], key=lambda s: s["overall"], reverse=True)
            out.append({
                "classId": str(c.id), "className": c.name, "subjectId": str(sub.id), "subjectName": sub.name,
                "attendancePct": rate(sm), "resultsPct": round(float(res.aggregate(x=Avg("score"))["x"]), 1) if res.exists() else None,
                "assignments": [{"label": x.week_start.isoformat(), "title": x.title, "pct": assignment_pct(AssignmentScore.objects.filter(assignment=x))} for x in assigns],
                "students": students, "best": ranked[:3], "needsAttention": list(reversed(ranked[-3:])),
            })
        return Response({"term": {"id": str(term.id), "name": term.name}, "allocations": out})

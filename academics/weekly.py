"""Weekly assignments: confirmation by the class teacher, locking, parent view, and term-mark blending."""
import datetime

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from portal.views import children_of
from schoolsetup.models import SchoolProfile
from students.models import SchoolClass, Student, Term
from tenancy.viewsets import get_param, parse_uuid

from .models import AssessmentSettings, AssignmentScore, ClassAssignment, ClassSubjectTeacher, Subject, SubjectResult, WeekConfirmation


def default_weight():
    p = SchoolProfile.objects.filter().first()
    return 0 if p and p.school_type == "JUNIOR_SCHOOL" else 20


def assessment_settings():
    s, _ = AssessmentSettings.objects.get_or_create(defaults={"assignment_weight": default_weight()})
    return s


def week_confirmed(school_class_id, week_start):
    return WeekConfirmation.objects.filter(school_class_id=school_class_id, week_start=week_start).exists()


def parse_monday(v):
    try:
        d = datetime.date.fromisoformat(str(v))
    except (TypeError, ValueError):
        raise ValidationError({"weekStart": "Use the format YYYY-MM-DD."})
    if d.weekday() != 0:
        raise ValidationError({"weekStart": "A week starts on a Monday."})
    return d


def pct(score, max_score):
    return float(score) / float(max_score) * 100


class AssessmentSettingsView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER")]

    def get(self, request):
        return Response({"assignmentWeight": float(assessment_settings().assignment_weight)})

    def put(self, request):
        if request.user.role != "ADMIN":
            raise PermissionDenied("Only the school admin sets how assignments count toward results.")
        try:
            w = float(request.data.get("assignment_weight"))
        except (TypeError, ValueError):
            raise ValidationError({"assignmentWeight": "Enter a percentage from 0 to 100."})
        if not 0 <= w <= 100:
            raise ValidationError({"assignmentWeight": "Enter a percentage from 0 to 100."})
        s = assessment_settings()
        s.assignment_weight = w
        s.save()
        return Response({"assignmentWeight": w})


class ConfirmWeekView(APIView):
    """Only the class teacher confirms a week, once every subject's scores for that week are complete."""
    permission_classes = [only("TEACHER")]

    def post(self, request):
        cls = SchoolClass.objects.filter(id=parse_uuid(request.data.get("class_id"), "classId")).first()
        if cls is None:
            raise NotFound("Class not found.")
        if str(cls.class_teacher_id) != str(request.user.id):
            raise PermissionDenied("Only the class teacher of this class confirms the week.")
        week = parse_monday(request.data.get("week_start"))
        if week_confirmed(cls.id, week):
            raise ValidationError({"detail": "This week is already confirmed and cannot be changed."})
        assignments = list(ClassAssignment.objects.filter(school_class=cls, week_start=week))
        if not assignments:
            raise ValidationError({"detail": "No assignments were set for this week."})
        students = list(Student.objects.filter(school_class=cls, status="ACTIVE"))
        missing = [a.title for a in assignments
                   if AssignmentScore.objects.filter(assignment=a, student__in=students, score__isnull=False).count() < len(students)]
        if missing:
            raise ValidationError({"detail": "Scores are still missing for: " + ", ".join(missing)})
        wc = WeekConfirmation.objects.create(school_class=cls, week_start=week, confirmed_by_id=request.user.id)
        return Response({"weekStart": wc.week_start, "confirmedAt": wc.confirmed_at, "assignments": len(assignments)}, status=201)


class WeeksView(APIView):
    """The weeks of a class, and whether each one is confirmed."""
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        cls = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        if cls is None:
            raise NotFound()
        weeks = {}
        for a in ClassAssignment.objects.filter(school_class=cls).order_by("week_start"):
            weeks.setdefault(a.week_start, []).append(a.title)
        confirmed = {w.week_start: w for w in WeekConfirmation.objects.filter(school_class=cls)}
        return Response([{"weekStart": wk, "assignments": titles, "confirmed": wk in confirmed,
                          "confirmedAt": confirmed[wk].confirmed_at if wk in confirmed else None}
                         for wk, titles in sorted(weeks.items())])


class ChildAssignmentsView(APIView):
    """Parents see only confirmed weeks."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        if not child.school_class_id:
            return Response([])
        out = []
        for a in ClassAssignment.objects.filter(school_class_id=child.school_class_id).select_related("subject").order_by("-week_start"):
            if not week_confirmed(child.school_class_id, a.week_start):
                continue
            sc = AssignmentScore.objects.filter(assignment=a, student=child).first()
            has = sc is not None and sc.score is not None
            out.append({"subject": a.subject.name, "title": a.title, "weekStart": a.week_start, "maxScore": float(a.max_score),
                        "score": float(sc.score) if has else None, "pct": round(pct(sc.score, a.max_score), 1) if has else None})
        return Response(out)


class FinalResultsView(APIView):
    """Term marks per student and subject. For colleges and universities the confirmed assignment average is blended in."""
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        cls = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        term = Term.objects.filter(id=parse_uuid(get_param(request, "term_id"), "termId")).first()
        if cls is None or term is None:
            raise NotFound()
        if request.user.role == "TEACHER" and str(cls.class_teacher_id) != str(request.user.id) \
                and not ClassSubjectTeacher.objects.filter(school_class=cls, teacher_id=request.user.id).exists():
            raise PermissionDenied("You do not teach or lead this class.")
        w = float(assessment_settings().assignment_weight)
        subject_ids = set(SubjectResult.objects.filter(school_class=cls, term=term).values_list("subject_id", flat=True))
        subject_ids |= set(ClassAssignment.objects.filter(school_class=cls, term=term).values_list("subject_id", flat=True))
        names = {s.id: s.name for s in Subject.objects.filter(id__in=subject_ids)}
        rows = []
        for st in Student.objects.filter(school_class=cls, status="ACTIVE").order_by("last_name", "first_name"):
            subs = []
            for sid in sorted(subject_ids, key=lambda x: names.get(x, "")):
                exam = SubjectResult.objects.filter(student=st, term=term, subject_id=sid).first()
                exam_score = float(exam.score) if exam and exam.score is not None else None
                confirmed = [a for a in ClassAssignment.objects.filter(school_class=cls, term=term, subject_id=sid)
                             if week_confirmed(cls.id, a.week_start)]
                vals = []
                for a in confirmed:
                    sc = AssignmentScore.objects.filter(assignment=a, student=st).first()
                    if sc and sc.score is not None:
                        vals.append(pct(sc.score, a.max_score))
                ap = round(sum(vals) / len(vals), 1) if vals else None
                if exam_score is None:
                    final = None
                elif w and ap is not None:
                    final = round(exam_score * (100 - w) / 100 + ap * w / 100, 1)
                else:
                    final = exam_score
                subs.append({"subject": names.get(sid, ""), "exam": exam_score, "assignmentPct": ap, "final": final})
            rows.append({"name": f"{st.first_name} {st.last_name}", "subjects": subs})
        return Response({"assignmentWeight": w, "students": rows})

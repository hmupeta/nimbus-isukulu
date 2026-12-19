from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import STAFF, only, role_permission
from students.models import SchoolClass, Student, Term
from tenancy.viewsets import TenantModelViewSet, get_param, parse_uuid

from . import serializers as s
from .access import my_class_ids
from .models import ClassSubjectTeacher, GradeScale, ResultAudit, Subject, SubjectResult
from .services import ORDER, class_status, lowest, term_snapshot

ADMIN_WRITES_STAFF_READ = role_permission(STAFF, {"ADMIN"})
EDITABLE = ("DRAFT", "RETURNED")


# ---------- setup resources ----------
class SubjectViewSet(TenantModelViewSet):
    model = Subject
    serializer_class = s.SubjectSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    search_fields = ("name", "code")
    ordering = ("name",)
    duplicate_message = "That subject already exists."


class GradeScaleViewSet(TenantModelViewSet):
    model = GradeScale
    serializer_class = s.GradeScaleSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    ordering = ("-min_score",)
    duplicate_message = "That grade already exists in the scale."


class AllocationViewSet(TenantModelViewSet):
    model = ClassSubjectTeacher
    serializer_class = s.AllocationSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    duplicate_message = "That class already has a teacher for this subject."

    def base_queryset(self):
        qs = ClassSubjectTeacher.objects.select_related("school_class", "subject", "teacher") \
            .order_by("school_class__name", "subject__name")
        u = self.request.user
        if u.role == "TEACHER":
            qs = qs.filter(teacher_id=u.id)
        class_id = self.request.query_params.get("classId")
        if class_id:
            qs = qs.filter(school_class_id=parse_uuid(class_id, "classId"))
        return qs


# ---------- helpers ----------
def parse_score(v, required=False):
    if v in (None, ""):
        if required:
            raise ValidationError({"score": "A score is required."})
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise ValidationError({"score": "Scores must be numbers."})
    if not d.is_finite() or d < 0 or d > 100:
        raise ValidationError({"score": "Scores must be between 0 and 100."})
    return d.quantize(Decimal("0.01"))


def num(d):
    return float(d) if d is not None else None


def load_ctx(request):
    class_id = parse_uuid(get_param(request, "class_id"), "classId")
    term_id = parse_uuid(get_param(request, "term_id"), "termId")
    school_class = SchoolClass.objects.select_related("class_teacher").filter(id=class_id).first()
    term = Term.objects.filter(id=term_id).first()
    if school_class is None or term is None:
        raise NotFound("Class or term not found.")
    return school_class, term


def require_class_teacher(request, school_class):
    if str(school_class.class_teacher_id) != str(request.user.id):
        raise PermissionDenied("Only the class teacher of this class can do this.")


def move(result, new_status, actor_id, note=""):
    old = result.status
    result.status = new_status
    result.save()
    ResultAudit.objects.create(result=result, from_status=old, to_status=new_status, actor_id=actor_id, note=note[:400])


def active_students(school_class):
    return list(Student.objects.filter(school_class=school_class, status="ACTIVE").order_by("last_name", "first_name"))


def ensure_rows(request, school_class, term, subject, students):
    """Rows for every active student, created on first open. Once a batch is locked (submitted or beyond),
    students who join later get no row: they never reopen or block a batch that already moved on."""
    out = {r.student_id: r for r in SubjectResult.objects.filter(term=term, subject=subject, student__in=students)}
    if all(r.status in EDITABLE for r in out.values()):
        for st in students:
            if st.id not in out:
                out[st.id], _ = SubjectResult.objects.get_or_create(
                    student=st, subject=subject, term=term,
                    defaults={"school_class": school_class, "entered_by_id": request.user.id})
    return out


def grade_lookup():
    scale = list(GradeScale.objects.order_by("-min_score"))

    def f(score):
        if score is None:
            return None
        for g in scale:
            if score >= g.min_score:
                return g.grade
        return None
    return f


# ---------- 1. subject teacher: enter results ----------
class GradebookView(APIView):
    permission_classes = [only("TEACHER")]

    def _setup(self, request):
        school_class, term = load_ctx(request)
        subject_id = parse_uuid(get_param(request, "subject_id"), "subjectId")
        if not ClassSubjectTeacher.objects.filter(school_class=school_class, subject_id=subject_id,
                                                  teacher_id=request.user.id).exists():
            raise PermissionDenied("You are not the subject teacher for this class and subject.")
        return school_class, term, Subject.objects.get(id=subject_id)

    def _payload(self, school_class, term, subject, students, rows):
        statuses = [rows[st.id].status for st in students]
        status = lowest(statuses) if students else "NOT_STARTED"
        reasons = [rows[st.id].return_reason for st in students if rows[st.id].return_reason]
        return {
            "class_id": str(school_class.id), "class_name": school_class.name,
            "subject_id": str(subject.id), "subject_name": subject.name,
            "term_id": str(term.id), "term_name": term.name,
            "status": status, "can_edit": status in EDITABLE and bool(students),
            "return_reason": reasons[0] if reasons else "",
            "rows": [{"result_id": str(rows[st.id].id), "student_id": str(st.id),
                      "student_name": f"{st.first_name} {st.last_name}", "admission_no": st.admission_no,
                      "score": num(rows[st.id].score), "comment": rows[st.id].comment,
                      "status": rows[st.id].status} for st in students],
        }

    def get(self, request):
        school_class, term, subject = self._setup(request)
        students = active_students(school_class)
        with transaction.atomic():
            rows = ensure_rows(request, school_class, term, subject, students)
        students = [st for st in students if st.id in rows]
        return Response(self._payload(school_class, term, subject, students, rows))

    def put(self, request):
        school_class, term, subject = self._setup(request)
        students = active_students(school_class)
        with transaction.atomic():
            rows = ensure_rows(request, school_class, term, subject, students)
            students = [st for st in students if st.id in rows]
            if any(r.status not in EDITABLE for r in rows.values()):
                return Response({"detail": "These results have been submitted and are locked."}, status=409)
            by_student = {str(sid): r for sid, r in rows.items()}
            for item in request.data.get("rows") or []:
                r = by_student.get(str(item.get("student_id")))
                if r is None:
                    raise ValidationError({"detail": "A student in the list is not in this class."})
                r.score = parse_score(item.get("score"))
                r.comment = str(item.get("comment") or "")[:300]
                r.entered_by_id = request.user.id
                r.save()
        return Response(self._payload(school_class, term, subject, students, rows))


class GradebookSubmitView(APIView):
    permission_classes = [only("TEACHER")]

    def post(self, request):
        helper = GradebookView()
        school_class, term, subject = helper._setup(request)
        students = active_students(school_class)
        with transaction.atomic():
            rows = ensure_rows(request, school_class, term, subject, students)
            students = [st for st in students if st.id in rows]
            if not students:
                raise ValidationError({"detail": "This class has no students."})
            todo = [r for r in rows.values() if r.status in EDITABLE]
            if not todo:
                return Response({"detail": "These results are already submitted."}, status=409)
            missing = [f"{st.first_name} {st.last_name}" for st in students if rows[st.id].score is None]
            if missing:
                raise ValidationError({"detail": f"Enter a score for every student before submitting. Missing: {', '.join(missing)}."})
            for r in todo:
                r.return_reason = ""
                move(r, "SUBMITTED", request.user.id, "Submitted to class teacher")
        return Response(helper._payload(school_class, term, subject, students, rows))


# ---------- 2/3. matrix for class teacher, headmaster, admin ----------
def build_matrix(school_class, term, user):
    allocs = list(ClassSubjectTeacher.objects.filter(school_class=school_class)
                  .select_related("subject", "teacher").order_by("subject__name"))
    students = active_students(school_class)
    sid = [st.id for st in students]
    cells = {(r.student_id, r.subject_id): r for r in
             SubjectResult.objects.filter(term=term, student_id__in=sid, subject_id__in=[a.subject_id for a in allocs])}
    grade = grade_lookup()
    subjects, notes = [], []
    for a in allocs:
        statuses = [cells[(i, a.subject_id)].status for i in sid if (i, a.subject_id) in cells]
        reason = next((cells[(i, a.subject_id)].return_reason for i in sid
                       if (i, a.subject_id) in cells and cells[(i, a.subject_id)].return_reason), "")
        st = lowest(statuses)  # NOT_STARTED when nobody has a result row yet
        subjects.append({"id": str(a.subject_id), "name": a.subject.name, "teacher_name": a.teacher.full_name,
                         "status": st, "return_reason": reason})
        if reason:
            notes.append({"subject": a.subject.name, "reason": reason})
    rows = []
    for stu in students:
        c, scores = {}, []
        for a in allocs:
            r = cells.get((stu.id, a.subject_id))
            c[str(a.subject_id)] = {"result_id": str(r.id) if r else None, "score": num(r.score) if r else None,
                                    "grade": grade(r.score) if r else None, "comment": r.comment if r else "",
                                    "status": r.status if r else "NOT_STARTED"}
            if r and r.score is not None:
                scores.append(float(r.score))
        rows.append({"id": str(stu.id), "name": f"{stu.first_name} {stu.last_name}", "admission_no": stu.admission_no,
                     "cells": c, "average": round(sum(scores) / len(scores), 1) if scores else None})
    sub_status = [x["status"] for x in subjects]
    status = lowest(sub_status) if subjects else "NOT_STARTED"
    is_ct = str(school_class.class_teacher_id) == str(user.id)
    all_are = lambda s_: bool(subjects) and all(x == s_ for x in sub_status)
    return {
        "class_id": str(school_class.id), "class_name": school_class.name,
        "class_teacher_name": school_class.class_teacher.full_name if school_class.class_teacher_id else None,
        "term_id": str(term.id), "term_name": term.name,
        "status": status, "subjects": subjects, "students": rows, "notes": notes,
        "can_adjust": is_ct and "SUBMITTED" in sub_status,
        "can_compile": is_ct and all_are("SUBMITTED"),
        "can_approve": user.role == "HEADMASTER" and all_are("COMPILED"),
        "can_return_to_class_teacher": user.role == "HEADMASTER" and "COMPILED" in sub_status,
    }


class MatrixView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        school_class, term = load_ctx(request)
        if request.user.role == "TEACHER":
            require_class_teacher(request, school_class)
        return Response(build_matrix(school_class, term, request.user))


class AdjustResultView(APIView):
    permission_classes = [only("TEACHER")]

    def patch(self, request, pk):
        r = SubjectResult.objects.select_related("school_class").filter(id=pk).first()
        if r is None:
            raise NotFound()
        require_class_teacher(request, r.school_class)
        if r.status != "SUBMITTED":
            return Response({"detail": "Only submitted results can be adjusted by the class teacher."}, status=409)
        old = r.score
        r.score = parse_score(request.data.get("score"), required=True)
        if "comment" in request.data:
            r.comment = str(request.data.get("comment") or "")[:300]
        r.save()
        ResultAudit.objects.create(result=r, from_status="SUBMITTED", to_status="SUBMITTED", actor_id=request.user.id,
                                   note=f"Score adjusted by class teacher: {old} -> {r.score}")
        return Response({"result_id": str(r.id), "score": num(r.score)})


class CompileReturnView(APIView):
    """Class teacher sends one subject back to its subject teacher."""
    permission_classes = [only("TEACHER")]

    def post(self, request):
        school_class, term = load_ctx(request)
        require_class_teacher(request, school_class)
        subject_id = parse_uuid(get_param(request, "subject_id"), "subjectId")
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Tell the subject teacher what to fix."})
        with transaction.atomic():
            rows = list(SubjectResult.objects.filter(term=term, subject_id=subject_id, status="SUBMITTED",
                                                     student__in=active_students(school_class)))
            if not rows:
                return Response({"detail": "Nothing to return: this subject is not in the submitted state."}, status=409)
            for r in rows:
                r.return_reason = reason[:300]
                move(r, "RETURNED", request.user.id, f"Returned by class teacher: {reason}")
        return Response(build_matrix(school_class, term, request.user))


class CompileSubmitView(APIView):
    """Class teacher compiles the whole class and passes it to the headmaster."""
    permission_classes = [only("TEACHER")]

    def post(self, request):
        school_class, term = load_ctx(request)
        require_class_teacher(request, school_class)
        with transaction.atomic():
            m = build_matrix(school_class, term, request.user)
            if not m["subjects"]:
                raise ValidationError({"detail": "No subjects are assigned to this class yet."})
            outstanding = [f"{x['name']} ({x['status'].replace('_', ' ').lower()})" for x in m["subjects"] if x["status"] != "SUBMITTED"]
            if outstanding:
                raise ValidationError({"detail": "Every subject must be submitted first. Outstanding: " + ", ".join(outstanding) + "."})
            for r in SubjectResult.objects.filter(term=term, status="SUBMITTED", student__in=active_students(school_class)):
                r.return_reason = ""
                move(r, "COMPILED", request.user.id, "Compiled by class teacher")
        return Response(build_matrix(school_class, term, request.user))


class ApproveView(APIView):
    permission_classes = [only("HEADMASTER")]

    def post(self, request):
        school_class, term = load_ctx(request)
        with transaction.atomic():
            m = build_matrix(school_class, term, request.user)
            if not m["can_approve"]:
                raise ValidationError({"detail": "Only a fully compiled class can be approved."})
            for r in SubjectResult.objects.filter(term=term, status="COMPILED", student__in=active_students(school_class)):
                move(r, "APPROVED", request.user.id, "Approved by headmaster")
            from notifications.service import queue_results_released
            for st in active_students(school_class):
                queue_results_released(st, term)  # parents are told their children's results are out
        return Response(build_matrix(school_class, term, request.user))


class ApprovalReturnView(APIView):
    """Headmaster sends the compiled class back to the class teacher."""
    permission_classes = [only("HEADMASTER")]

    def post(self, request):
        school_class, term = load_ctx(request)
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Tell the class teacher what to fix."})
        with transaction.atomic():
            rows = list(SubjectResult.objects.filter(term=term, status="COMPILED", student__in=active_students(school_class)))
            if not rows:
                return Response({"detail": "Nothing to return: no compiled results for this class."}, status=409)
            for r in rows:
                r.return_reason = f"Headmaster: {reason}"[:300]
                move(r, "SUBMITTED", request.user.id, f"Returned by headmaster: {reason}")
        return Response(build_matrix(school_class, term, request.user))


class OverviewView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER")]

    def get(self, request):
        term_id = get_param(request, "term_id")
        term = Term.objects.filter(id=parse_uuid(term_id, "termId")).first() if term_id else \
            (Term.objects.filter(is_current=True).first() or Term.objects.order_by("-start_date").first())
        if term is None:
            return Response({"term": None, "classes": []})
        snap = term_snapshot(term.id)
        classes = SchoolClass.objects.select_related("class_teacher").order_by("name")
        out = []
        for c in classes:
            subs = snap.get(c.id, {})
            counts = {}
            for st in subs.values():
                counts[st] = counts.get(st, 0) + 1
            out.append({"class_id": str(c.id), "class_name": c.name,
                        "class_teacher_name": c.class_teacher.full_name if c.class_teacher_id else None,
                        "status": class_status(subs), "subjects_total": len(subs),
                        "subjects_by_status": counts})
        return Response({"term": {"id": str(term.id), "name": term.name}, "classes": out})

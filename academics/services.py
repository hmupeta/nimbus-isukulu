from collections import defaultdict

from students.models import Student

from .models import ClassSubjectTeacher, SubjectResult

ORDER = ["NOT_STARTED", "DRAFT", "RETURNED", "SUBMITTED", "COMPILED", "APPROVED"]


def lowest(statuses):
    statuses = list(statuses)
    return min(statuses, key=ORDER.index) if statuses else "NOT_STARTED"


def term_snapshot(term_id):
    """For one term: {class_id: {subject_id: status}} for every allocated subject. A subject's status is the
    LOWEST status among the students who have a result row. Students who joined after results were
    locked have no row and are ignored, so they never reopen a finished class."""
    by_class = defaultdict(list)
    for sid, cid in Student.objects.filter(status="ACTIVE", school_class__isnull=False).values_list("id", "school_class_id"):
        by_class[cid].append(sid)
    status_of = {(st, sub): s for st, sub, s in
                 SubjectResult.objects.filter(term_id=term_id).values_list("student_id", "subject_id", "status")}
    out = defaultdict(dict)
    for a in ClassSubjectTeacher.objects.all():
        studs = by_class.get(a.school_class_id, [])
        present = [status_of[(s, a.subject_id)] for s in studs if (s, a.subject_id) in status_of]
        out[a.school_class_id][a.subject_id] = lowest(present) if present else "NOT_STARTED"
    return out


def class_status(subject_statuses):
    return lowest(subject_statuses.values()) if subject_statuses else "NOT_STARTED"

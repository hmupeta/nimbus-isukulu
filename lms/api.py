from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from academics.models import ClassSubjectTeacher
from portal.views import children_of
from students.models import Student
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Course, Lesson, Quiz

STAFF = ("ADMIN", "HEADMASTER", "TEACHER")


def visible_courses(user):
    qs = Course.objects.select_related("subject", "school_class", "teacher").order_by("school_class__name", "subject__name")
    if user.role in ("ADMIN", "HEADMASTER"):
        return qs
    ids = ClassSubjectTeacher.objects.filter(teacher_id=user.id).values_list("school_class_id", "subject_id")
    from django.db.models import Q
    q = Q(pk__in=[])
    for c, s in ids:
        q |= Q(school_class_id=c, subject_id=s)
    return qs.filter(q)


def course_dict(c):
    return {"id": str(c.id), "name": c.name, "subject": c.subject.name, "className": c.school_class.name, "teacher": c.teacher.full_name if c.teacher_id else None,
            "published": c.published, "lessons": c.lessons.count(), "quizzes": c.quizzes.count()}


class CoursesView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        return Response([course_dict(c) for c in visible_courses(request.user)])

    def post(self, request):
        d = request.data
        from students.models import SchoolClass
        from academics.models import Subject
        cls = SchoolClass.objects.filter(id=parse_uuid(d.get("class_id"), "classId")).first()
        subj = Subject.objects.filter(id=parse_uuid(d.get("subject_id"), "subjectId")).first()
        if cls is None or subj is None:
            raise ValidationError({"detail": "Choose the class and the subject."})
        name = str(d.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": "Name the course."})
        course = Course(name=name[:150], subject=subj, school_class=cls, teacher_id=request.user.id)
        service.ensure_run(request.user, course)
        course.save()
        return Response(course_dict(course), status=201)


class CourseDetailView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request, pk):
        c = visible_courses(request.user).filter(id=pk).first()
        if c is None:
            raise NotFound()
        return Response({**course_dict(c),
                         "lessons": [{"id": str(l.id), "order": l.order, "title": l.title, "content": l.content, "link": l.link} for l in c.lessons.all()],
                         "quizzes": [{"id": str(q.id), "title": q.title, "passMark": float(q.pass_mark),
                                      "questions": [{"text": x.text, "options": x.options, "correct": x.correct_index} for x in q.questions.all()]} for q in c.quizzes.all()]})

    def patch(self, request, pk):
        c = Course.objects.filter(id=pk).first()
        if c is None:
            raise NotFound()
        service.ensure_run(request.user, c)
        if "published" in request.data:
            c.published = bool(request.data["published"])
            c.save()
        return Response(course_dict(c))


class LessonView(APIView):
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        c = Course.objects.filter(id=pk).first()
        if c is None:
            raise NotFound()
        service.ensure_run(request.user, c)
        title = str(request.data.get("title") or "").strip()
        if not title:
            raise ValidationError({"title": "Give the lesson a title."})
        order = c.lessons.count() + 1
        Lesson.objects.create(course=c, order=order, title=title[:150], content=str(request.data.get("content") or ""), link=str(request.data.get("link") or "")[:200])
        return Response(course_dict(c), status=201)


class QuizView(APIView):
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        c = Course.objects.filter(id=pk).first()
        if c is None:
            raise NotFound()
        service.ensure_run(request.user, c)
        q = service.create_quiz(c, str(request.data.get("title") or "Quiz"), request.data.get("pass_mark"), request.data.get("questions") or [])
        return Response({"id": str(q.id), "title": q.title}, status=201)


class AttemptView(APIView):
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        q = Quiz.objects.select_related("course__subject", "course__school_class").filter(id=pk).first()
        if q is None:
            raise NotFound()
        st = Student.objects.select_related("school_class").filter(id=parse_uuid(request.data.get("student_id"), "studentId")).first()
        if st is None:
            raise NotFound("Student not found.")
        a = service.record_attempt(q, st, [int(x) for x in (request.data.get("answers") or [])], request.user)
        return Response({"score": float(a.score), "passed": a.passed, "passMark": float(q.pass_mark)}, status=201)


class CompleteLessonView(APIView):
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        l = Lesson.objects.select_related("course__subject", "course__school_class").filter(id=pk).first()
        if l is None:
            raise NotFound()
        st = Student.objects.select_related("school_class").filter(id=parse_uuid(request.data.get("student_id"), "studentId")).first()
        if st is None:
            raise NotFound("Student not found.")
        service.complete_lesson(l, st, request.user)
        return Response({"completed": True})


class ProgressView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request, pk):
        c = visible_courses(request.user).filter(id=pk).first()
        if c is None:
            raise NotFound()
        rows = [service.progress(c, s) for s in Student.objects.filter(school_class=c.school_class, status="ACTIVE").order_by("last_name", "first_name")]
        return Response({"course": c.name, "students": rows,
                         "needHelp": [r["name"] for r in rows if r["status"] == "needs help"]})


class ChildLearningView(APIView):
    """Parents see the courses their child's class follows, and the child's progress in each."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        courses = Course.objects.filter(school_class=child.school_class, published=True).select_related("subject") if child.school_class_id else Course.objects.none()
        return Response([{"course": c.name, "subject": c.subject.name, "teacher": c.teacher.full_name if c.teacher_id else None,
                          **{k: v for k, v in service.progress(c, child).items() if k not in ("studentId", "name")}} for c in courses])

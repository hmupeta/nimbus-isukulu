from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from academics.models import ClassSubjectTeacher
from students.models import Student

from .models import Attempt, Course, LessonDone, Question, Quiz


def can_run(user, course):
    """The admin, head teacher, or the teacher allocated to this class and subject runs the course."""
    if user.role in ("ADMIN", "HEADMASTER"):
        return True
    return ClassSubjectTeacher.objects.filter(school_class_id=course.school_class_id, subject_id=course.subject_id, teacher_id=user.id).exists()


def ensure_run(user, course):
    if not can_run(user, course):
        raise PermissionDenied("Only the teacher allocated to this class and subject runs this course.")


def ensure_in_class(course, student):
    if student.school_class_id != course.school_class_id or student.status != "ACTIVE":
        raise ValidationError({"student": f"{student.first_name} is not an active student in {course.school_class.name}."})


def create_quiz(course, title, pass_mark, questions):
    if not questions:
        raise ValidationError({"questions": "A quiz needs at least one question."})
    with transaction.atomic():
        quiz = Quiz.objects.create(course=course, title=title[:150], pass_mark=Decimal(str(pass_mark or 60)))
        for i, q in enumerate(questions, 1):
            opts = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
            if len(opts) < 2:
                raise ValidationError({"questions": f"Question {i} needs at least two options."})
            try:
                ci = int(q.get("correct_index"))
            except (TypeError, ValueError):
                raise ValidationError({"questions": f"Question {i} needs the number of the correct option."})
            if not 0 <= ci < len(opts):
                raise ValidationError({"questions": f"Question {i}: the correct option must be one of the options."})
            Question.objects.create(quiz=quiz, order=i, text=str(q.get("text") or "").strip()[:500], options=opts, correct_index=ci)
    return quiz


def record_attempt(quiz, student, answers, user):
    course = quiz.course
    ensure_run(user, course)
    if not course.published:
        raise ValidationError({"detail": "Publish the course before recording quiz attempts."})
    ensure_in_class(course, student)
    qs = list(quiz.questions.all())
    if len(answers) != len(qs):
        raise ValidationError({"answers": f"This quiz has {len(qs)} questions; {len(answers)} answers were given."})
    correct = sum(1 for q, a in zip(qs, answers) if a == q.correct_index)
    score = (Decimal(correct) * 100 / Decimal(len(qs))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return Attempt.objects.create(quiz=quiz, student=student, answers=answers, score=score, passed=score >= quiz.pass_mark, recorded_by_id=user.id)


def complete_lesson(lesson, student, user):
    ensure_run(user, lesson.course)
    ensure_in_class(lesson.course, student)
    done, _ = LessonDone.objects.get_or_create(lesson=lesson, student=student, defaults={"recorded_by_id": user.id})
    return done


def progress(course, student):
    lessons = list(course.lessons.all())
    done = LessonDone.objects.filter(student=student, lesson__in=lessons).count()
    quizzes = []
    for q in course.quizzes.all():
        best = Attempt.objects.filter(quiz=q, student=student).order_by("-score").first()
        quizzes.append({"quiz": q.title, "best": float(best.score) if best else None, "passed": bool(best and best.passed), "pass_mark": float(q.pass_mark)})
    scores = [x["best"] for x in quizzes if x["best"] is not None]
    avg = round(sum(scores) / len(scores), 1) if scores else None
    lesson_pct = round(100.0 * done / len(lessons), 1) if lessons else None
    status = "not started"
    if done or scores:
        status = "on track"
        if avg is not None and any(x["best"] is not None and not x["passed"] for x in quizzes):
            status = "needs help"
    return {"studentId": str(student.id), "name": f"{student.first_name} {student.last_name}", "lessonsDone": done,
            "lessonsTotal": len(lessons), "lessonPct": lesson_pct, "quizzes": quizzes, "quizAverage": avg, "status": status}

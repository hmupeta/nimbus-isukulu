from django.db import models

from tenancy.models import TenantModel


class Course(TenantModel):
    """A course for one class and one subject, run by the teacher allocated to it."""
    name = models.CharField(max_length=150)
    subject = models.ForeignKey("academics.Subject", on_delete=models.PROTECT, related_name="+")
    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.PROTECT, related_name="courses")
    teacher = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Lesson(TenantModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="lessons")
    order = models.IntegerField()
    title = models.CharField(max_length=150)
    content = models.TextField(blank=True)
    link = models.URLField(blank=True)

    class Meta:
        ordering = ["order"]


class Quiz(TenantModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="quizzes")
    title = models.CharField(max_length=150)
    pass_mark = models.DecimalField(max_digits=5, decimal_places=2, default=60)


class Question(TenantModel):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    order = models.IntegerField()
    text = models.CharField(max_length=500)
    options = models.JSONField(default=list)
    correct_index = models.IntegerField()

    class Meta:
        ordering = ["order"]


class Attempt(TenantModel):
    """Every attempt is kept. The best score counts for progress; a retake never erases an earlier one."""
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="lms_attempts")
    answers = models.JSONField(default=list)
    score = models.DecimalField(max_digits=5, decimal_places=2)
    passed = models.BooleanField(default=False)
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    taken_at = models.DateTimeField(auto_now_add=True)


class LessonDone(TenantModel):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="completions")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="lms_lessons_done")
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "lesson", "student"], name="uniq_lesson_done")]

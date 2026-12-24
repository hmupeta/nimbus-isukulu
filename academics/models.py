from django.db import models

from tenancy.models import TenantModel


class Subject(TenantModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_subject_per_school")]

    def __str__(self):
        return self.name


class ClassSubjectTeacher(TenantModel):
    """Who teaches which subject in which class."""
    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)
    teacher = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "school_class", "subject"], name="uniq_subject_per_class")]


class GradeScale(TenantModel):
    """Score -> grade. Each school defines its own (A-F, or 1-9, ...). Highest min_score <= score wins."""
    grade = models.CharField(max_length=10)
    min_score = models.DecimalField(max_digits=5, decimal_places=2)
    remark = models.CharField(max_length=60, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "grade"], name="uniq_grade_per_scale")]


class SubjectResult(TenantModel):
    """One student's result in one subject for one term, moving through the approval chain:
    DRAFT/RETURNED (subject teacher) -> SUBMITTED (class teacher) -> COMPILED (headmaster) -> APPROVED (parents can see)."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT"
        RETURNED = "RETURNED"
        SUBMITTED = "SUBMITTED"
        COMPILED = "COMPILED"
        APPROVED = "APPROVED"

    student = models.ForeignKey("students.Student", on_delete=models.PROTECT)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)
    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.PROTECT)
    term = models.ForeignKey("students.Term", on_delete=models.PROTECT)
    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    comment = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    return_reason = models.CharField(max_length=300, blank=True)
    entered_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "student", "subject", "term"], name="uniq_result_per_term")]


class ResultAudit(TenantModel):
    """Permanent trail of every status change or score adjustment."""
    result = models.ForeignKey(SubjectResult, on_delete=models.CASCADE, related_name="+")
    from_status = models.CharField(max_length=20)
    to_status = models.CharField(max_length=20)
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=400, blank=True)
    at = models.DateTimeField(auto_now_add=True)


class ClassAssignment(TenantModel):
    """A piece of work a subject teacher sets for a class, usually weekly. The teacher decides how often."""
    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.PROTECT, related_name="assignments")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="+")
    term = models.ForeignKey("students.Term", on_delete=models.PROTECT, related_name="+")
    title = models.CharField(max_length=150)
    week_start = models.DateField()
    due_on = models.DateField(null=True, blank=True)
    max_score = models.DecimalField(max_digits=6, decimal_places=2, default=10)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)


class AssignmentScore(TenantModel):
    assignment = models.ForeignKey(ClassAssignment, on_delete=models.CASCADE, related_name="scores")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="+")
    score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)   # null = not yet marked
    comment = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "assignment", "student"], name="uniq_assignment_score_per_student")]


class AssessmentSettings(TenantModel):
    """How much weekly assignments count toward the term mark. 0 = not counted (junior schools)."""
    assignment_weight = models.DecimalField(max_digits=5, decimal_places=2, default=0)


class WeekConfirmation(TenantModel):
    """The class teacher confirms a class's weekly assignments. After this, that week cannot be changed."""
    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.PROTECT, related_name="+")
    week_start = models.DateField()
    confirmed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    confirmed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "school_class", "week_start"], name="uniq_week_confirmation")]

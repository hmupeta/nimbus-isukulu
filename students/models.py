from django.db import models

from tenancy.models import TenantModel


class AcademicYear(TenantModel):
    name = models.CharField(max_length=50)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_year_per_school")]


class Term(TenantModel):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT)
    name = models.CharField(max_length=50)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "academic_year", "name"], name="uniq_term_per_year")]


class GradeLevel(TenantModel):
    name = models.CharField(max_length=50)
    sort_order = models.IntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_grade_per_school")]


class SchoolClass(TenantModel):
    grade_level = models.ForeignKey(GradeLevel, on_delete=models.PROTECT)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT)
    name = models.CharField(max_length=50)
    class_teacher = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "academic_year", "name"], name="uniq_class_per_year")]


class Guardian(TenantModel):
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    whatsapp_number = models.CharField(max_length=30, blank=True)
    whatsapp_opt_out = models.BooleanField(default=False)  # parent asked not to receive WhatsApp messages


class Student(TenantModel):
    # the student's own login, once the school creates one (students from age ~10 upward in colleges; junior schools optional)
    user = models.OneToOneField("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="student_login")
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE"
        GRADUATED = "GRADUATED"
        TRANSFERRED = "TRANSFERRED"
        WITHDRAWN = "WITHDRAWN"

    admission_no = models.CharField(max_length=30)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, blank=True)
    school_class = models.ForeignKey(SchoolClass, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "admission_no"], name="uniq_admission_per_school")]

    def __str__(self):
        return f"{self.admission_no} {self.first_name} {self.last_name}"


class StudentGuardian(TenantModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    guardian = models.ForeignKey(Guardian, on_delete=models.CASCADE)
    relationship = models.CharField(max_length=30, blank=True)
    is_primary = models.BooleanField(default=False)  # billing + WhatsApp contact

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "guardian"], name="uniq_student_guardian")]


class AttendanceRecord(TenantModel):
    class Status(models.TextChoices):
        PRESENT = "PRESENT"
        ABSENT = "ABSENT"
        LATE = "LATE"
        EXCUSED = "EXCUSED"

    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    school_class = models.ForeignKey(SchoolClass, null=True, blank=True, on_delete=models.SET_NULL)
    attendance_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices)
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "student", "attendance_date"], name="uniq_attendance_per_day")]

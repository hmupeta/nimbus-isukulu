from rest_framework import serializers

from .models import AcademicYear, Guardian, GradeLevel, SchoolClass, Student, StudentGuardian, Term


class GradeLevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeLevel
        fields = ["id", "name", "sort_order"]


class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = ["id", "name", "start_date", "end_date", "is_current"]


class TermSerializer(serializers.ModelSerializer):
    academic_year_name = serializers.CharField(source="academic_year.name", read_only=True)

    class Meta:
        model = Term
        fields = ["id", "academic_year", "academic_year_name", "name", "start_date", "end_date", "is_current"]


class SchoolClassSerializer(serializers.ModelSerializer):
    grade_level_name = serializers.CharField(source="grade_level.name", read_only=True)
    academic_year_name = serializers.CharField(source="academic_year.name", read_only=True)
    class_teacher_name = serializers.CharField(source="class_teacher.full_name", read_only=True, default=None)
    student_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = SchoolClass
        fields = ["id", "name", "grade_level", "grade_level_name", "academic_year", "academic_year_name",
                  "class_teacher", "class_teacher_name", "student_count"]


class GuardianSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default=None)

    class Meta:
        model = Guardian
        fields = ["id", "first_name", "last_name", "phone", "whatsapp_number", "whatsapp_opt_out", "email", "user", "user_email"]


class StudentGuardianSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    guardian_name = serializers.SerializerMethodField()

    class Meta:
        model = StudentGuardian
        fields = ["id", "student", "student_name", "guardian", "guardian_name", "relationship", "is_primary"]

    def get_student_name(self, o):
        return f"{o.student.first_name} {o.student.last_name}"

    def get_guardian_name(self, o):
        return f"{o.guardian.first_name} {o.guardian.last_name}"


class StudentSerializer(serializers.ModelSerializer):
    class_name = serializers.CharField(source="school_class.name", read_only=True, default=None)

    class Meta:
        model = Student
        fields = ["id", "admission_no", "first_name", "last_name", "gender", "date_of_birth",
                  "school_class", "class_name", "status"]

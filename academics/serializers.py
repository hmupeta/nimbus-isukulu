from rest_framework import serializers

from .models import ClassSubjectTeacher, GradeScale, Subject


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ["id", "name", "code"]


class GradeScaleSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeScale
        fields = ["id", "grade", "min_score", "remark"]


class AllocationSerializer(serializers.ModelSerializer):
    class_name = serializers.CharField(source="school_class.name", read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    teacher_name = serializers.CharField(source="teacher.full_name", read_only=True)

    class Meta:
        model = ClassSubjectTeacher
        fields = ["id", "school_class", "class_name", "subject", "subject_name", "teacher", "teacher_name"]

    def validate_teacher(self, user):
        if user.role != "TEACHER" or not user.is_enabled:
            raise serializers.ValidationError("Choose an active user with the Teacher role.")
        return user

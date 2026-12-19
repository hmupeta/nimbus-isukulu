from students.models import SchoolClass

from .models import ClassSubjectTeacher


def my_class_ids(user_id):
    """Classes a teacher leads (class teacher) or teaches a subject in."""
    led = set(SchoolClass.objects.filter(class_teacher_id=user_id).values_list("id", flat=True))
    taught = set(ClassSubjectTeacher.objects.filter(teacher_id=user_id).values_list("school_class_id", flat=True))
    return led | taught

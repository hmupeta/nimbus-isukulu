import datetime

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.db import transaction

from academics.models import ClassSubjectTeacher, GradeScale, Subject
from accounts.models import SchoolSettings, User
from fees.models import FeeItem
from students.models import AcademicYear, Guardian, GradeLevel, SchoolClass, Student, StudentGuardian, Term
from tenancy.context import tenant_context
from tenancy.provisioning import create_school

PASSWORD = "ChangeMe123!"
DEMO = {
    "school-a": ("Demo School A", ["Alice", "Brian", "Chanda", "Mutale"], ["Banda", "Phiri", "Mwale", "Zulu"]),
    "school-b": ("Demo School B", ["Dalitso", "Esther", "Fred", "Grace"], ["Tembo", "Lungu", "Sakala", "Daka"]),
}
STAFF = [("headmaster", "HEADMASTER", "Mrs Chileshe (Headmaster)"), ("finance", "FINANCE", "Mr Bwalya (Bursar)"),
         ("teacher1", "TEACHER", "Mr Mulenga (Teacher)"), ("teacher2", "TEACHER", "Ms Tembo (Teacher)"),
         ("teacher3", "TEACHER", "Mr Phiri (Teacher)"), ("parent1", "PARENT", "Mrs Banda (Parent)"),
         ("parent2", "PARENT", "Mr Lungu (Parent)")]
SCALE = [("A", 80, "Excellent"), ("B", 70, "Very good"), ("C", 60, "Good"), ("D", 50, "Satisfactory"),
         ("E", 40, "Pass"), ("F", 0, "Fail")]


class Command(BaseCommand):
    help = "DEV ONLY: two demo schools with staff in every role, classes, subjects, parents and fee items. Safe to re-run."

    def handle(self, *args, **options):
        using = "owner"
        pw_hash = make_password(PASSWORD)
        for slug, (name, firsts, lasts) in DEMO.items():
            tenant = create_school(slug, name, f"admin@{slug}.test", PASSWORD, using=using)
            with tenant_context(tenant.id, using=using):
                with transaction.atomic(using=using):
                    self.build(using, slug, name, firsts, lasts, pw_hash)
            self.stdout.write(f"  {slug}: admin / headmaster / finance / teacher1-3 / parent1-2 @{slug}.test")
        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Password for every demo user: {PASSWORD}"))

    def build(self, using, slug, name, firsts, lasts, pw_hash):
        goc = lambda M, **kw: M.objects.using(using).get_or_create(**kw)[0]
        users = {k: goc(User, email=f"{k}@{slug}.test", defaults={"password": pw_hash, "full_name": f, "role": r})
                 for k, r, f in STAFF}
        year = goc(AcademicYear, name="2026", defaults=dict(start_date=datetime.date(2026, 1, 12), end_date=datetime.date(2026, 12, 4), is_current=True))
        for t, (a, b), cur in [("Term 1", ((2026, 1, 12), (2026, 4, 10)), False), ("Term 2", ((2026, 5, 4), (2026, 8, 7)), False),
                               ("Term 3", ((2026, 9, 7), (2026, 12, 4)), True)]:
            goc(Term, academic_year=year, name=t, defaults=dict(start_date=datetime.date(*a), end_date=datetime.date(*b), is_current=cur))
        term3 = Term.objects.using(using).get(academic_year=year, name="Term 3")
        grade = goc(GradeLevel, name="Grade 8", defaults={"sort_order": 8})
        c8a = goc(SchoolClass, name="8A", academic_year=year, defaults={"grade_level": grade})
        c8b = goc(SchoolClass, name="8B", academic_year=year, defaults={"grade_level": grade})
        for c, t in ((c8a, "teacher1"), (c8b, "teacher2")):
            if c.class_teacher_id is None:
                c.class_teacher = users[t]
                c.save(using=using)
        studs = [goc(Student, admission_no=f"2026-{i:03d}",
                     defaults=dict(first_name=f, last_name=l, school_class=c8a if i <= 2 else c8b))
                 for i, (f, l) in enumerate(zip(firsts, lasts), start=1)]
        subs = {n: goc(Subject, name=n, defaults={"code": c}) for n, c in
                [("Mathematics", "MATH"), ("English", "ENG"), ("Science", "SCI"), ("Social Studies", "SST")]}
        plan = [(c8a, "Mathematics", "teacher1"), (c8a, "English", "teacher1"), (c8a, "Science", "teacher3"), (c8a, "Social Studies", "teacher3"),
                (c8b, "Mathematics", "teacher2"), (c8b, "English", "teacher2"), (c8b, "Science", "teacher3"), (c8b, "Social Studies", "teacher3")]
        for c, s, t in plan:
            goc(ClassSubjectTeacher, school_class=c, subject=subs[s], defaults={"teacher": users[t]})
        for g, m, r in SCALE:
            goc(GradeScale, grade=g, defaults={"min_score": m, "remark": r})
        goc(FeeItem, name="Tuition", term=term3, grade_level=None, defaults={"amount": 1800})
        goc(FeeItem, name="PTA levy", term=term3, grade_level=None, defaults={"amount": 150})
        g1 = goc(Guardian, user=users["parent1"], defaults=dict(first_name="Mrs", last_name="Banda", phone="0977000001", whatsapp_number="0977000001"))
        g2 = goc(Guardian, user=users["parent2"], defaults=dict(first_name="Mr", last_name="Lungu", phone="0977000002", whatsapp_number="0977000002"))
        goc(StudentGuardian, student=studs[0], guardian=g1, defaults={"relationship": "Mother", "is_primary": True})
        goc(StudentGuardian, student=studs[2], guardian=g1, defaults={"relationship": "Guardian", "is_primary": True})
        goc(StudentGuardian, student=studs[1], guardian=g2, defaults={"relationship": "Father", "is_primary": True})
        st = SchoolSettings.objects.using(using).first()
        if st is None:
            SchoolSettings.objects.using(using).create(
                contact_phone="0211 000000", address="Plot 1, Demo Road, Lusaka",
                payment_instructions=f"Pay at the school bursar's office, or deposit to Demo Bank, account name \"{name}\", "
                                     "account number 0000000000. Mobile money: MTN/Airtel 0977 000000. "
                                     "Always quote the invoice number as the reference, then give the bursar your proof of payment.")

"""Bulk import of students (with guardians and optional parent logins) and staff, from .csv or .xlsx.
Two steps: a dry run that checks EVERY row and reports problems, then the real import, which only
runs when the file has no problems. Nothing is half-imported."""
import csv
import datetime
import io
import re
from collections import defaultdict

import openpyxl
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import only
from accounts.views import make_temporary_password
from students.models import Guardian, SchoolClass, Student, StudentGuardian

MAX_ROWS, MAX_BYTES = 2000, 2 * 1024 * 1024

ALIASES = {
    "admission_number": "admission_no", "admission": "admission_no", "adm_no": "admission_no", "admission_no_": "admission_no",
    "firstname": "first_name", "lastname": "last_name", "surname": "last_name", "dob": "date_of_birth", "birth_date": "date_of_birth",
    "class_name": "class", "grade_class": "class", "parent_name": "guardian_name", "parent_phone": "guardian_phone",
    "guardian_mobile": "guardian_phone", "parent_whatsapp": "guardian_whatsapp", "parent_email": "guardian_email",
    "fullname": "full_name",
}

STUDENT_TEMPLATE = (
    "admission_no,first_name,last_name,gender,date_of_birth,class,guardian_name,guardian_phone,guardian_whatsapp,guardian_email,relationship\n"
    "2027-001,Mary,Banda,Female,2013-05-14,8A,Mrs Esther Banda,0977000001,0977000001,esther.banda@example.com,Mother\n"
    "2027-002,Peter,Banda,Male,2011-02-03,8A,Mrs Esther Banda,0977000001,0977000001,esther.banda@example.com,Mother\n"
)
STAFF_TEMPLATE = (
    "full_name,email,role,password\n"
    "Mr John Phiri,john.phiri@example.com,TEACHER,\n"
    "Mrs Ruth Zulu,ruth.zulu@example.com,FINANCE,\n"
)


# ---------- reading the file ----------
def norm_header(h):
    k = re.sub(r"[^a-z0-9]+", "_", str(h or "").strip().lower()).strip("_")
    return ALIASES.get(k, k)


def cell(v):
    if v is None:
        return ""
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def read_table(upload, required):
    if upload is None:
        raise ValidationError({"detail": "Choose a file to upload."})
    if upload.size > MAX_BYTES:
        raise ValidationError({"detail": "That file is too large (limit 2 MB)."})
    name = upload.name.lower()
    try:
        if name.endswith(".xlsx"):
            wb = openpyxl.load_workbook(upload, read_only=True, data_only=True)
            raw = [list(r) for r in wb.active.iter_rows(values_only=True)]
        elif name.endswith(".csv"):
            data = upload.read()
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("cp1252", errors="replace")
            raw = list(csv.reader(io.StringIO(text)))
        else:
            raise ValidationError({"detail": "Upload a .csv or .xlsx file."})
    except ValidationError:
        raise
    except Exception:
        raise ValidationError({"detail": "That file could not be read. Save it again as .csv or .xlsx and retry."})
    raw = [r for r in raw if any(cell(c) for c in r)]
    if not raw:
        raise ValidationError({"detail": "The file is empty."})
    header = [norm_header(h) for h in raw[0]]
    missing = [c for c in required if c not in header]
    if missing:
        raise ValidationError({"detail": f"Missing column(s): {', '.join(missing)}. Download the template to see the expected columns."})
    if len(raw) - 1 > MAX_ROWS:
        raise ValidationError({"detail": f"Too many rows (limit {MAX_ROWS}). Split the file."})
    rows = []
    for i, r in enumerate(raw[1:], start=2):
        d = {h: cell(r[j]) if j < len(r) else "" for j, h in enumerate(header) if h}
        d["_row"] = i
        rows.append(d)
    return rows


def flag(request, name, default=False):
    v = request.data.get(name)
    return default if v is None else str(v).lower() in ("1", "true", "yes", "on")


def norm_phone(p):
    d = re.sub(r"\D", "", p or "")
    if d.startswith("260") and len(d) == 12:
        d = "0" + d[3:]
    if len(d) == 9 and d[0] in "79":  # Excel drops the leading zero of numbers stored as numbers
        d = "0" + d
    return d


def parse_date(v):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    return None


def valid_email(v):
    try:
        validate_email(v)
        return True
    except DjangoValidationError:
        return False


def split_name(full):
    parts = full.split()
    return (" ".join(parts[:-1]), parts[-1]) if len(parts) > 1 else ("", parts[0] if parts else "")


def class_resolver():
    by_name = defaultdict(list)
    for c in SchoolClass.objects.select_related("academic_year"):
        by_name[c.name.strip().lower()].append(c)

    def resolve(name):
        cands = by_name.get(name.strip().lower(), [])
        if len(cands) > 1:
            cands = [c for c in cands if c.academic_year.is_current] or cands
        if not cands:
            return None, f"Class '{name}' does not exist. Create it first under Classes."
        if len(cands) > 1:
            return None, f"Class name '{name}' is ambiguous (it exists in several academic years)."
        return cands[0], None
    return resolve


# ---------- students ----------
def validate_students(rows, create_logins):
    resolve = class_resolver()
    existing = {s.admission_no: s for s in Student.objects.all()}
    guardian_keys = {}
    for g in Guardian.objects.all():
        k = norm_phone(g.phone) or (g.email or "").lower()
        if k:
            guardian_keys[k] = g
    user_emails = {u.email.lower(): u for u in User.objects.all()}
    errors, clean, seen = [], [], set()
    new_keys, login_emails = set(), set()
    for r in rows:
        errs = []
        adm, first, last = r.get("admission_no", ""), r.get("first_name", ""), r.get("last_name", "")
        if not adm or not first or not last:
            errs.append("admission_no, first_name and last_name are all required.")
        if adm in seen:
            errs.append(f"Admission number {adm} appears more than once in this file.")
        seen.add(adm)
        gender = r.get("gender", "")
        if gender:
            g = {"m": "Male", "male": "Male", "f": "Female", "female": "Female"}.get(gender.lower())
            if g is None:
                errs.append("gender must be Male or Female.")
            gender = g or ""
        dob = None
        if r.get("date_of_birth"):
            dob = parse_date(r["date_of_birth"])
            if dob is None:
                errs.append("date_of_birth must look like 2013-05-14 or 14/05/2013.")
        cls = None
        if r.get("class"):
            cls, e = resolve(r["class"])
            if e:
                errs.append(e)
        gname, gphone, gwa, gemail = r.get("guardian_name", ""), norm_phone(r.get("guardian_phone", "")), \
            norm_phone(r.get("guardian_whatsapp", "")), r.get("guardian_email", "").lower()
        if gemail and not valid_email(gemail):
            errs.append("guardian_email is not a valid email address.")
            gemail = ""
        guardian = None
        if gname or gphone or gemail:
            if not gname:
                errs.append("guardian_name is required when guardian details are given.")
            else:
                guardian = {"name": gname, "phone": gphone, "whatsapp": gwa or gphone, "email": gemail,
                            "relationship": r.get("relationship", "")}
                key = gphone or gemail
                if key and key not in guardian_keys and key not in new_keys:
                    new_keys.add(key)
                if create_logins and gemail:
                    u = user_emails.get(gemail)
                    g_existing = guardian_keys.get(key)
                    if u is not None and u.role != "PARENT":
                        errs.append(f"{gemail} already belongs to a staff account, so it cannot be used as a parent login.")
                    elif u is None or (g_existing is not None and g_existing.user_id is None):
                        login_emails.add(gemail)
        if errs:
            errors += [{"row": r["_row"], "message": m} for m in errs]
        else:
            clean.append({"row": r["_row"], "admission_no": adm, "first_name": first, "last_name": last, "gender": gender,
                          "dob": dob, "school_class": cls, "guardian": guardian, "update": adm in existing})
    summary = {"total_rows": len(rows), "to_create": sum(1 for c in clean if not c["update"]),
               "to_update": sum(1 for c in clean if c["update"]), "guardians_to_create": len(new_keys),
               "parent_logins_to_create": len(login_emails)}
    return clean, errors, summary


def import_students(clean, create_logins):
    existing = {s.admission_no: s for s in Student.objects.all()}
    gmap = {}
    for g in Guardian.objects.all():
        k = norm_phone(g.phone) or (g.email or "").lower()
        if k:
            gmap[k] = g
    users = {u.email.lower(): u for u in User.objects.all()}
    out = {"created": 0, "updated": 0, "guardians_created": 0, "links_created": 0, "parent_logins_created": 0}
    creds = []
    for c in clean:
        stu = existing.get(c["admission_no"])
        if stu:
            stu.first_name, stu.last_name = c["first_name"], c["last_name"]
            if c["gender"]:
                stu.gender = c["gender"]
            if c["dob"]:
                stu.date_of_birth = c["dob"]
            if c["school_class"]:
                stu.school_class = c["school_class"]
            stu.save()
            out["updated"] += 1
        else:
            stu = Student.objects.create(admission_no=c["admission_no"], first_name=c["first_name"], last_name=c["last_name"],
                                         gender=c["gender"], date_of_birth=c["dob"], school_class=c["school_class"])
            existing[c["admission_no"]] = stu
            out["created"] += 1
        gd = c["guardian"]
        if not gd:
            continue
        key = gd["phone"] or gd["email"]
        g = gmap.get(key) if key else None
        if g is None:
            first, last = split_name(gd["name"])
            g = Guardian.objects.create(first_name=first, last_name=last, phone=gd["phone"], whatsapp_number=gd["whatsapp"], email=gd["email"])
            if key:
                gmap[key] = g
            out["guardians_created"] += 1
        _, made = StudentGuardian.objects.get_or_create(
            student=stu, guardian=g,
            defaults={"relationship": gd["relationship"], "is_primary": not StudentGuardian.objects.filter(student=stu, is_primary=True).exists()})
        out["links_created"] += int(made)
        if create_logins and g.email and g.user_id is None:
            u = users.get(g.email.lower())
            if u is None:
                temp = make_temporary_password()
                u = User(email=g.email.lower(), full_name=gd["name"], role="PARENT", must_change_password=True, password=make_password(temp))
                u.save()
                users[u.email.lower()] = u
                creds.append({"email": u.email, "full_name": u.full_name, "role": "PARENT", "temporary_password": temp})
                out["parent_logins_created"] += 1
            g.user = u
            g.save()
    out["credentials"] = creds
    return out


# ---------- staff ----------
STAFF_ROLES = {"ADMIN", "HEADMASTER", "TEACHER", "FINANCE", "PARENT"}


def validate_staff(rows):
    emails = {u.email.lower() for u in User.objects.all()}
    errors, clean, seen = [], [], set()
    for r in rows:
        errs = []
        name, email, role, pw = r.get("full_name", ""), r.get("email", "").lower(), r.get("role", "").upper().replace(" ", "_"), r.get("password", "")
        if not name:
            errs.append("full_name is required.")
        if not email or not valid_email(email):
            errs.append("email is missing or not valid.")
        elif email in emails:
            errs.append(f"{email} already has an account.")
        elif email in seen:
            errs.append(f"{email} appears more than once in this file.")
        seen.add(email)
        if role not in STAFF_ROLES:
            errs.append("role must be one of: " + ", ".join(sorted(STAFF_ROLES)) + ".")
        if pw and len(pw) < 8:
            errs.append("password must be at least 8 characters (or leave it blank to generate one).")
        if errs:
            errors += [{"row": r["_row"], "message": m} for m in errs]
        else:
            clean.append({"row": r["_row"], "full_name": name, "email": email, "role": role, "password": pw})
    return clean, errors, {"total_rows": len(rows), "to_create": len(clean)}


def import_staff(clean):
    creds = []
    for c in clean:
        temp = c["password"] or make_temporary_password()
        User(email=c["email"], full_name=c["full_name"], role=c["role"], must_change_password=True,
             password=make_password(temp)).save()
        creds.append({"email": c["email"], "full_name": c["full_name"], "role": c["role"], "temporary_password": temp})
    return {"created": len(clean), "credentials": creds}


# ---------- views ----------
class _ImportView(APIView):
    permission_classes = [only("ADMIN")]
    parser_classes = [MultiPartParser]
    required = ()

    def post(self, request):
        rows = read_table(request.FILES.get("file"), self.required)
        dry = flag(request, "dry_run", True)
        result = self.run(request, rows, dry)
        return result


class ImportStudentsView(_ImportView):
    required = ("admission_no", "first_name", "last_name")

    def run(self, request, rows, dry):
        logins = flag(request, "create_parent_logins")
        clean, errors, summary = validate_students(rows, logins)
        if dry:
            preview = [{"row": c["row"], "admission_no": c["admission_no"], "name": f"{c['first_name']} {c['last_name']}",
                        "class_name": c["school_class"].name if c["school_class"] else None,
                        "guardian": c["guardian"]["name"] if c["guardian"] else None, "action": "update" if c["update"] else "create"}
                       for c in clean[:15]]
            return Response({**summary, "errors": errors, "preview": preview})
        if errors:
            return Response({"detail": "The file still has problems. Check it again and fix them first.", "errors": errors}, status=400)
        with transaction.atomic():
            return Response(import_students(clean, logins))


class ImportStaffView(_ImportView):
    required = ("full_name", "email", "role")

    def run(self, request, rows, dry):
        clean, errors, summary = validate_staff(rows)
        if dry:
            preview = [{"row": c["row"], "name": c["full_name"], "email": c["email"], "role": c["role"]} for c in clean[:15]]
            return Response({**summary, "errors": errors, "preview": preview})
        if errors:
            return Response({"detail": "The file still has problems. Check it again and fix them first.", "errors": errors}, status=400)
        with transaction.atomic():
            return Response(import_staff(clean))


class TemplateView(APIView):
    permission_classes = [only("ADMIN")]

    def get(self, request, kind):
        body = {"students": STUDENT_TEMPLATE, "staff": STAFF_TEMPLATE}.get(kind)
        if body is None:
            raise ValidationError({"detail": "Unknown template."})
        resp = HttpResponse(body, content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{kind}-import-template.csv"'
        return resp

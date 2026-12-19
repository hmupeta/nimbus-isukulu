from django.db import models

from tenancy.models import Tenant, TenantModel


def school_logo_path(instance, filename):
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    return f"logos/{instance.tenant_id}/logo{ext}"


class SchoolProfile(TenantModel):
    """What kind of institution this is. It sets the billing period and which exeat rules apply."""
    class Type(models.TextChoices):
        JUNIOR_SCHOOL = "JUNIOR_SCHOOL"
        SCHOOL = "SCHOOL"
        COLLEGE = "COLLEGE"
        UNIVERSITY = "UNIVERSITY"

    school_type = models.CharField(max_length=20, choices=Type.choices, default=Type.SCHOOL)
    logo = models.FileField(upload_to=school_logo_path, null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant"], name="uniq_school_profile")]


def profile_dict(p):
    t = p.school_type
    junior = t == SchoolProfile.Type.JUNIOR_SCHOOL
    semester = t in (SchoolProfile.Type.COLLEGE, SchoolProfile.Type.UNIVERSITY)
    return {"schoolType": t,
            "billingPeriod": "SEMESTER" if semester else "TERM",
            "billingPeriodLabel": "semester" if semester else "term",
            "exeatsEnabled": junior,                       # exeats are a junior-school feature
            "exeatApprover": "WARDEN" if junior else None,  # the warden approves; no parent approval step
            "parentSeesExeats": junior}                     # parents see the exits their child makes, junior schools only


def school_logo_url(tenant):
    """The public address of this school's logo, or empty if none has been uploaded."""
    p = SchoolProfile.objects.filter(tenant_id=tenant.id).first() if tenant else None
    if p is None or not p.logo:
        return ""
    return f"/api/public/schools/{tenant.slug}/logo?v={p.id}"

import uuid

from django.db import models

from .context import NIL_UUID, get_current_tenant_id


class Tenant(models.Model):
    """One school. Has no row-level security: it is looked up by slug before a tenant is known."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=63, unique=True)
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=20, default="ACTIVE")
    currency = models.CharField(max_length=3, default="ZMW")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.slug


class TenantManager(models.Manager):
    """Filters every query to the current school. No tenant in context -> matches nothing (fails closed)."""

    def get_queryset(self):
        return super().get_queryset().filter(tenant_id=get_current_tenant_id() or NIL_UUID)


class TenantModel(models.Model):
    """Base class for EVERY school-owned table. Every such table also needs an RLS migration
    (see tenancy/rls.py); run `python manage.py check_rls` to verify none was forgotten."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, editable=False, related_name="+")

    objects = TenantManager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self._state.adding and self.tenant_id is None:
            tid = get_current_tenant_id()
            if tid is None:
                raise RuntimeError("No school in context: cannot save a school-owned row.")
            self.tenant_id = tid
        super().save(*args, **kwargs)

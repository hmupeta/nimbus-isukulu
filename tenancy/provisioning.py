from django.contrib.auth.hashers import make_password
from django.db import transaction

from accounts.models import User

from .context import tenant_context
from .models import Tenant


def create_school(slug, name, admin_email, admin_password, using="owner"):
    """Create a school and its first admin. Idempotent. Runs as the owner role,
    which is ALSO subject to row-level security, so we act as that school explicitly."""
    tenant, _ = Tenant.objects.using(using).get_or_create(slug=slug, defaults={"name": name})
    with tenant_context(tenant.id, using=using):
        with transaction.atomic(using=using):
            User.objects.using(using).get_or_create(
                email=admin_email.lower(),
                defaults={
                    "password": make_password(admin_password),
                    "full_name": f"Admin ({name})",
                    "role": User.Role.ADMIN,
                },
            )
    return tenant

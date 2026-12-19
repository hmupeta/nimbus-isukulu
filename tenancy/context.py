import contextvars
import uuid
from contextlib import contextmanager

from django.db import connections

NIL_UUID = uuid.UUID(int=0)
_current = contextvars.ContextVar("current_tenant", default=None)


def get_current_tenant_id():
    return _current.get()


def _set_db_tenant(using, value):
    with connections[using].cursor() as cur:
        cur.execute("select set_config('app.tenant_id', %s, false)", [value])


@contextmanager
def tenant_context(tenant_id, using="default"):
    """Act as one school: sets the Python-side filter AND the Postgres session
    variable that row-level security reads. Always reset on exit."""
    tenant_id = uuid.UUID(str(tenant_id))
    token = _current.set(tenant_id)
    try:
        _set_db_tenant(using, str(tenant_id))
        yield tenant_id
    finally:
        try:
            _set_db_tenant(using, "")
        finally:
            _current.reset(token)

import datetime

import jwt
from django.conf import settings


def issue_token(user):
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": str(user.id),
        "tenant": str(user.tenant_id),
        "role": user.role,
        "name": user.full_name,
        "iat": now,
        "exp": now + datetime.timedelta(hours=settings.JWT_TTL_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token):
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])

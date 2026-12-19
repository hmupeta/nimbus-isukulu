"""Encrypts per-school secrets (such as a WhatsApp access token) before they are stored in the database."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _key():
    explicit = os.environ.get("SECRETS_KEY")
    if explicit:
        return explicit.encode()
    # Development only: derive a key from the Django secret. Production must set SECRETS_KEY.
    return base64.urlsafe_b64encode(hashlib.sha256(("secrets:" + settings.SECRET_KEY).encode()).digest())


def encrypt(text):
    return Fernet(_key()).encrypt(text.encode()).decode() if text else ""


def decrypt(token):
    if not token:
        return ""
    try:
        return Fernet(_key()).decrypt(token.encode()).decode()
    except InvalidToken:
        return ""  # key changed or data damaged: treat as "not set" so the admin re-enters it

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
import dj_database_url # Add this at the top of your file


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-django-secret-change-before-real-use-0123456789")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
# config/settings.py

# Option A: Hardcode it (Easiest)
ALLOWED_HOSTS = [
    'nimbus-isukulu.onrender.com', 
    'localhost', 
    '127.0.0.1'
]

INSTALLED_APPS = [
    "rest_framework",
    "tenancy",
    "accounts",
    "students",
    "academics",
    "fees",
    "notifications",
    "payments",
    "billing",
    "accounting",
    "payroll",
    "attendance",
    "announcements",
    "conduct",
    "leave",
    "chat",
    "transport",
    "accommodation",
    "schoolsetup",
    "infirmary",
    "admissions",
    "library",
    "lms",
    "studentportal",
    "schoolsite",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "tenancy.middleware.TenantMiddleware",
]

# Now put the static settings BELOW the bracket
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

ROOT_URLCONF = "config.urls"

# The React app is pre-built into frontend/dist and served by Django, so Node is not needed to run it.
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
WSGI_APPLICATION = "config.wsgi.application"



# Delete the _db function entirely.
# Replace the DATABASES dictionary with this:
DATABASES = {
    # The running app: connects as school_app (not superuser, NOBYPASSRLS), so row-level security is enforced.
    "default": dj_database_url.config(
        env="DATABASE_URL",
        conn_max_age=600,
        ssl_require=os.environ.get("DB_SSLMODE", "require") == "require",
    ),
    # Migrations and admin commands only: python manage.py migrate --database=owner
    "owner": dj_database_url.config(
        env="OWNER_DATABASE_URL",
        conn_max_age=600,
        ssl_require=os.environ.get("DB_SSLMODE", "require") == "require",
    ),
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "Africa/Lusaka"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.authentication.TenantJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["config.camel.CamelCaseJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["config.camel.CamelCaseJSONParser"],
    "UNAUTHENTICATED_USER": None,
}

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-only-jwt-secret-change-before-real-use-0123456789")
JWT_TTL_HOURS = 8

REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"login": os.environ.get("LOGIN_RATE", "10/min"), "pay": os.environ.get("PAY_RATE", "10/min")}
REST_FRAMEWORK["NUM_PROXIES"] = int(os.environ["NUM_PROXIES"]) if os.environ.get("NUM_PROXIES") else None  # set to 1 behind nginx/Caddy

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}

if not DEBUG:
    # Refuse to start in production mode with the built-in development secrets.
    if "dev-only" in SECRET_KEY or "dev-only" in JWT_SECRET:
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY and JWT_SECRET to long random values when DJANGO_DEBUG=0.")
    if os.environ.get("APP_DB_PASSWORD", "app_pw") == "app_pw" or os.environ.get("OWNER_DB_PASSWORD", "owner_pw") == "owner_pw":
        raise ImproperlyConfigured("Change the database passwords (APP_DB_PASSWORD, OWNER_DB_PASSWORD) when DJANGO_DEBUG=0.")
    if not os.environ.get("SECRETS_KEY"):
        raise ImproperlyConfigured("Set SECRETS_KEY (generate with: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\") when DJANGO_DEBUG=0.")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "0") == "1"
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "0"))
    SECURE_CONTENT_TYPE_NOSNIFF = True

# Chat attachments live here, outside the public web root. They are only served through an authorised download.
MEDIA_ROOT = BASE_DIR / "media"

CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_ORIGINS", "").split(",") if o.strip()]

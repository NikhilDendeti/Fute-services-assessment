"""Django settings. All secrets and environment-specific values come from env vars."""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CSRF_TRUSTED_ORIGINS=(list, []),
    COOKIE_SECURE=(bool, False),
)
environ.Env.read_env(BASE_DIR / ".env", encoding="utf-8-sig")  # tolerate the BOM Windows editors add

_DEV_SECRET = "dev-insecure-change-me"
SECRET_KEY = env("SECRET_KEY", default=_DEV_SECRET)
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

# --- Deployment behind a TLS-terminating proxy (Railway, etc.) ---
BEHIND_PROXY = env.bool("BEHIND_PROXY", default=False)
if BEHIND_PROXY:
    # Railway terminates TLS and forwards the original scheme, so Django must trust it.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    if not DEBUG and SECRET_KEY == _DEV_SECRET:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured("Set a real SECRET_KEY environment variable for deployment.")
if env("RAILWAY_ENVIRONMENT", default=""):
    # Railway's public domains and its health checker (healthcheck.railway.app) must be accepted.
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, ".railway.app", ".up.railway.app"]
    _public = env("RAILWAY_PUBLIC_DOMAIN", default="")
    if _public:
        ALLOWED_HOSTS.append(_public)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "apps.accounts",
    "apps.tenancy",
    "apps.rbac",
    "apps.projects",
    "apps.changes",
    "apps.alerts",
    "apps.audit",
    "apps.api",
    "apps.core",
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
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# PostgreSQL in real environments (DATABASE_URL=postgres://...); SQLite only as a zero-setup local fallback.
DATABASES = {"default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --- Sessions / CSRF (frontend proxies /api so everything is same-origin) ---
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = env("COOKIE_SECURE")
CSRF_COOKIE_SECURE = env("COOKIE_SECURE")

# --- DRF ---
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.auth.SessionAuth401"],
    "DEFAULT_PERMISSION_CLASSES": ["apps.rbac.permissions.HasOrgPermission"],
    "DEFAULT_PAGINATION_CLASS": "apps.api.pagination.StandardPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.api.errors.exception_handler",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "login": env("THROTTLE_LOGIN", default="10/min"),
        "upload": env("THROTTLE_UPLOAD", default="30/min"),
        "compare": env("THROTTLE_COMPARE", default="10/min"),
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Project Change Desk API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# --- AI ---
AI_PROVIDER = env("AI_PROVIDER", default="openai")  # "openai" | "fake"
OPENAI_API_KEY = env("OPENAI_API_KEY", default="")
OPENAI_MODEL = env("OPENAI_MODEL", default="gpt-4o-mini")
OPENAI_TEMPERATURE = env.float("OPENAI_TEMPERATURE", default=None)
AI_TIMEOUT_SECONDS = env.int("AI_TIMEOUT_SECONDS", default=30)
AI_MAX_ATTEMPTS = env.int("AI_MAX_ATTEMPTS", default=5)
AI_MAX_INPUT_CHARS = env.int("AI_MAX_INPUT_CHARS", default=40000)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}

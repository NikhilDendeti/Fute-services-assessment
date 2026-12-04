"""Test settings: fast hashing, no throttling noise, fake AI provider.
In-memory sqlite by default; set TEST_DATABASE_URL=postgres://... to run the suite on PostgreSQL."""
import environ

from .settings import *  # noqa: F401,F403

_env = environ.Env()
DATABASES = {"default": _env.db("TEST_DATABASE_URL", default="sqlite:///:memory:")}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
AI_PROVIDER = "fake"
REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {"login": "10000/min", "upload": "10000/min", "compare": "10000/min"},
}

from datetime import timedelta
from pathlib import Path

import environ
from corsheaders.defaults import default_headers

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="dev-insecure-change-me")
DEBUG = env("DEBUG", default=True)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["*"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    "core",
    "users",
    "auths",
    "market",
    "admin_audit",
    "contact",
    "workspace",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
}

AUTH_USER_MODEL = "users.User"
DATABASE_ROUTERS = ["core.tenancy.TenantRouter"]  # per-user schemas, see core/tenancy.py
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "static"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:4200", "http://127.0.0.1:4200"])
CORS_ALLOW_CREDENTIALS = True
# Layouts use optimistic concurrency: the browser must be allowed to SEND If-Match and to READ ETag.
CORS_ALLOW_HEADERS = (*default_headers, "if-match")
CORS_EXPOSE_HEADERS = ["ETag", "Retry-After"]  # Retry-After lets the browser wait out a 429

REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
WS_GATEWAY_URL = env("WS_GATEWAY_URL", default="ws://localhost:8400/ws/market/")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["core.authentication.CustomJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["core.permissions.IsAuthenticatedUser"],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardPagination",
    "PAGE_SIZE": 50,
    "EXCEPTION_HANDLER": "core.exceptions.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": ["core.throttles.TierRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "auth": "10/min",
        "contact": env("CONTACT_RATE", default="5/hour"),
        "tier_free": "60/min",
        "tier_pro": "300/min",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:4200")
# Dev convenience: new accounts are verified immediately. Set False in staging/prod.
AUTO_VERIFY_EMAIL = env.bool("AUTO_VERIFY_EMAIL", default=DEBUG)
EMAIL_BACKEND = env(
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@zicon.local")
CONTACT_RECIPIENT = env("CONTACT_RECIPIENT", default="")  # where "Contact us" mails are forwarded

PASSWORD_RESET_TIMEOUT = 3600  # reset links expire after 1 hour

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_SECURE = not DEBUG
REFRESH_COOKIE_SAMESITE = "Lax"

SPECTACULAR_SETTINGS = {"TITLE": "Market API", "VERSION": "1.0.0"}

CELERY_BROKER_URL = REDIS_URL
CELERY_BEAT_SCHEDULE = {
    "purge-expired-candles": {
        "task": "market.tasks.purge_expired_candles",
        "schedule": 15 * 60,
    },
    "purge-deleted-accounts": {
        "task": "users.tasks.purge_deleted_accounts",
        "schedule": 24 * 3600,
    },
    "downgrade-expired-pro": {
        "task": "users.tasks.downgrade_expired_pro",
        "schedule": 5 * 60,
    },
}

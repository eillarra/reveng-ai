"""Django base settings for RevEngAI."""

import os
from pathlib import Path
from urllib.parse import urlparse

from django.contrib.messages import constants as messages


BASE_DIR = Path(__file__).resolve().parent.parent.parent
PACKAGE_ROOT = BASE_DIR / "reveng_ai"
SITE_ROOT = PACKAGE_ROOT / "site"

ENV = os.environ.get("DJANGO_ENV", "development")
DEBUG = True

ADMINS = (("eillarra", "eneko.illarramendi@ugent.be"),)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "DJANGO_SECRET_KEY")
SITE_ID = int(os.environ.get("SITE_ID", 1))

INSTALLED_APPS = [
    "whitenoise.runserver_nostatic",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.sessions",
    "django.contrib.sitemaps",
    "django.contrib.sites",
    "django.contrib.staticfiles",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "huey.contrib.djhuey",
    "reveng_ai.ugent_provider",
    "reveng_ai",
    "reveng_ai.site",
    "django_for_agents",
    "django.contrib.admin",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.cache.UpdateCacheMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.http.ConditionalGetMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.cache.FetchFromCacheMiddleware",
]

ROOT_URLCONF = "reveng_ai.urls"
WSGI_APPLICATION = "reveng_ai.wsgi.application"

db = urlparse(os.environ.get("DATABASE_URL", "mysql://root:@localhost:3306/reveng_ai"))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": db.path[1:],
        "USER": db.username or "",
        "PASSWORD": db.password or "",
        "HOST": db.hostname or "localhost",
        "PORT": db.port or 3306,
        "TIME_ZONE": "Europe/Brussels",
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
USE_TZ = True
TIME_ZONE = "Europe/Brussels"
USE_I18N = False
LANGUAGE_CODE = "en"
FIRST_DAY_OF_WEEK = 1

AUTH_USER_MODEL = "reveng_ai.User"
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "homepage"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.BCryptPasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.Argon2PasswordHasher",
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]

SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_PROVIDERS = {
    "ugent": {
        "EMAIL_AUTHENTICATION": True,
        "TENANT": os.environ.get("UGENT_TENANT_ID", "organizations"),
    },
}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [SITE_ROOT / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "debug": DEBUG,
            "context_processors": [
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.debug",
                "django.template.context_processors.media",
                "django.template.context_processors.static",
                "django.template.context_processors.tz",
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

MESSAGE_TAGS = {messages.ERROR: "danger"}

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

STATIC_URL = "/static/"
STATIC_ROOT = SITE_ROOT / "www" / "static"
STATICFILES_DIRS = [SITE_ROOT / "static"]
STATICFILES_FINDERS = (
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
    "django.contrib.staticfiles.finders.FileSystemFinder",
)

FILE_UPLOAD_PERMISSIONS = 0o644
MEDIA_URL = "/media/"
MEDIA_ROOT = SITE_ROOT / "www" / "media"

SITE_URL = "http://localhost:8000"


# https://huey.readthedocs.io/en/latest/django.html

HUEY = {
    "name": "reveng-ai",
    "immediate": True,
}

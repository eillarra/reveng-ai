"""Production settings for RevEngAI."""

import logging
import os
import re
from urllib.parse import urlsplit, urlunsplit

import sentry_sdk
from django.core.exceptions import DisallowedHost, ImproperlyConfigured
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration
from sentry_sdk.types import DataCollectionUserOptions, Event, Hint

from reveng_ai.services.s3 import S3_CLIENT_CONFIG

from .base import *  # noqa: F401, F403


_secret_key = os.environ.get("DJANGO_SECRET_KEY")
if not _secret_key:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY environment variable must be set in production.")
SECRET_KEY = _secret_key


DEBUG = False
_site_host = (os.environ.get("DJANGO_ALLOWED_HOST") or "").strip() or "revengai.ugent.be"
if "://" in _site_host or "/" in _site_host:
    raise ImproperlyConfigured(f"DJANGO_ALLOWED_HOST must be a bare hostname (got {_site_host!r}).")
_allowed_hosts = [_site_host]
if nomad_ip := os.environ.get("NOMAD_IP_http"):  # noqa: SIM112 -- Nomad names it after the port label.
    _allowed_hosts.append(nomad_ip)
ALLOWED_HOSTS = tuple(_allowed_hosts)
SITE_URL = f"https://{_site_host}"
MEDIA_ROOT = "/storage/media/"

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_REFERRER_POLICY = "strict-origin"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_USE_SESSIONS = True


# https://docs.djangoproject.com/en/dev/ref/settings/#storages
# https://django-storages.readthedocs.io/en/latest/

AWS_S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL")
AWS_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY")
AWS_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_KEY")
AWS_STORAGE_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME")
AWS_S3_REGION_NAME = os.environ.get("S3_REGION_NAME", "eu-west-1")
AWS_QUERYSTRING_AUTH = False
AWS_IS_GZIPPED = True
AWS_S3_CLIENT_CONFIG = S3_CLIENT_CONFIG

STORAGES = {
    "default": {"BACKEND": "reveng_ai.services.s3.S3Storage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}


# https://docs.sentry.io/platforms/python/guides/django/
# https://github.com/getsentry/sentry-python/issues/149#issuecomment-1056642777


def before_send(event: Event, hint: Hint) -> Event | None:
    """Filter out noisy exceptions from Sentry."""
    if "exc_info" in hint:
        _, exc_value, _ = hint["exc_info"]
        if isinstance(exc_value, DisallowedHost):
            return None
    return event


# Sentry SDK 3 dropped ``send_default_pii`` and now collects more by default
# (user info, bodies, queue payloads, frame locals). Query strings and cookies
# carry signed tokens and session data, and Huey error events would otherwise
# record task arguments.
# https://docs.sentry.io/platforms/python/migration/2.x-to-3.x/#data-collection
_SENTRY_DATA_COLLECTION: DataCollectionUserOptions = {
    "user_info": False,
    "http_bodies": [],
    "queues": False,
    "database_query_data": False,
    "graphql": {"document": False, "variables": False},
    "gen_ai": {"inputs": False, "outputs": False},
    "mcp": {"inputs": False, "outputs": False},
    # Name-based filtering would still send locals such as the request repr.
    "stack_frame_variables": False,
    "http_headers": {
        "request": {
            # Substring terms on top of the SDK's built-in credential list.
            "mode": "denylist",
            "terms": ["forwarded", "-ip", "remote-", "via", "-user", "referer"],
        },
    },
    "cookies": {"mode": "off"},
    "url_query_params": {"mode": "off"},
}

sentry_sdk.init(  # pyright: ignore[reportUnusedCallResult]
    dsn=os.environ.get("SENTRY_DJANGO_DSN", None),
    release=os.environ.get("GIT_REV", None),
    environment=os.environ.get("DJANGO_ENV", "production"),
    integrations=[
        DjangoIntegration(cache_spans=True, middleware_spans=True, signals_spans=True),
        RedisIntegration(),
        # SDK 3 logs at ``level`` and above; ``event_level`` stays unset.
        LoggingIntegration(level=logging.WARNING),
    ],
    before_send=before_send,
    traces_sample_rate=0.1,
    data_collection=_SENTRY_DATA_COLLECTION,
)


# https://docs.djangoproject.com/en/dev/topics/cache/

# ``REDIS_URL`` is database-less; each consumer selects its own logical DB,
# so one shared Valkey instance can host several apps. The defaults are the
# standalone pair; a shared deployment must set its allocated DBs.
_REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")
_REDIS_PARTS = urlsplit(_REDIS_URL)
if _REDIS_PARTS.scheme not in {"redis", "rediss"} or not _REDIS_PARTS.netloc:
    raise ImproperlyConfigured("REDIS_URL must be a redis:// or rediss:// URL.")
if _REDIS_PARTS.path not in ("", "/"):
    raise ImproperlyConfigured("REDIS_URL must not include a database path.")


def _redis_db(env_var: str, default: str) -> int:
    """Returns the non-negative logical DB number from ``env_var``."""
    value = os.environ.get(env_var, default)
    if not value.isdigit():
        raise ImproperlyConfigured(f"{env_var} must be a non-negative integer (got {value!r}).")
    return int(value)


_REDIS_CACHE_DB = _redis_db("REDIS_CACHE_DB", "0")
_REDIS_HUEY_DB = _redis_db("REDIS_HUEY_DB", "1")
if _REDIS_CACHE_DB == _REDIS_HUEY_DB:
    raise ImproperlyConfigured("REDIS_CACHE_DB and REDIS_HUEY_DB must differ.")


def _redis_url(db: int) -> str:
    """Returns the Redis URL pointing at the given logical DB."""
    return urlunsplit(_REDIS_PARTS._replace(path=f"/{db}"))


CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": _redis_url(_REDIS_CACHE_DB),
        "KEY_PREFIX": "reveng_ai",
    },
    "staticfiles": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "django-staticfiles",
    },
}

CACHE_MIDDLEWARE_SECONDS = 30
USE_ETAGS = True


# https://docs.djangoproject.com/en/dev/topics/email/

DEFAULT_FROM_EMAIL = "RevEngAI <no-reply@ugent.be>"
SERVER_EMAIL = "no-reply@ugent.be"
EMAIL_SUBJECT_PREFIX = "[RevEngAI] "

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": "smtprelay.ugent.be",
            "port": 25,
        },
    },
}


# https://huey.readthedocs.io/en/latest/django.html

HUEY = {
    "huey_class": "huey.RedisHuey",
    "immediate": False,
    "name": "reveng-ai",
    "connection": {
        "url": _redis_url(_REDIS_HUEY_DB),
    },
}


# https://github.com/MrBin99/django-vite


def immutable_file_test(_path: str, url: str) -> re.Match[str] | None:
    """Test if a file is immutable based on hash in filename."""
    return re.match(r"^.+\.[0-9a-f]{8,12}\..+$", url)


WHITENOISE_IMMUTABLE_FILE_TEST = immutable_file_test


# https://docs.djangoproject.com/en/dev/topics/logging/
# Django 5.1+ attaches mail_admins to the `django` logger. Point it at the
# console instead: Django no longer mails error logs, and Sentry keeps
# capturing the exceptions (and logs at WARNING and above).

LOGGING = {
    "version": 1,
    # Must stay False. True disables pre-existing loggers, so their records
    # never reach Sentry's logging integration or any handler.
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "ERROR",  # only ERROR records reach stderr
            "formatter": "verbose",
        },
        "null": {
            "class": "logging.NullHandler",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        # Bots with foreign Host headers: 400, no mail, no console noise.
        "django.security.DisallowedHost": {
            "handlers": ["null"],
            "propagate": False,
        },
    },
}

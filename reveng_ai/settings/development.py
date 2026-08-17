"""Development settings for RevEngAI."""

import os

from .base import *  # noqa: F401, F403


DEBUG = True
ALLOWED_HOSTS = ("localhost",)
INTERNAL_IPS = ("127.0.0.1",)

try:
    import debug_toolbar  # noqa: F401

    INSTALLED_APPS = [*INSTALLED_APPS, "debug_toolbar"]  # noqa: F405
    MIDDLEWARE = [*MIDDLEWARE, "debug_toolbar.middleware.DebugToolbarMiddleware"]  # noqa: F405
except ModuleNotFoundError:
    pass

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"},
}
CACHE_MIDDLEWARE_SECONDS = 20

AWS_S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL")
AWS_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY")
AWS_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_KEY")
AWS_STORAGE_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME")
AWS_S3_REGION_NAME = os.environ.get("S3_REGION_NAME", "eu-west-1")
AWS_QUERYSTRING_AUTH = False
AWS_IS_GZIPPED = True

# When developing against a production-like database, allow reading media from S3
# so file metadata and previews work without local copies.
USE_S3_MEDIA = os.environ.get("DEV_USE_S3_MEDIA", "").lower() in {"1", "true", "yes"} or all(
    [AWS_S3_ENDPOINT_URL, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_STORAGE_BUCKET_NAME]
)

if USE_S3_MEDIA:
    STORAGES = {
        "default": {"BACKEND": "reveng_ai.services.s3.S3Storage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

# https://docs.djangoproject.com/en/dev/topics/email/

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}

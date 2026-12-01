"""Django base settings for RevEngAI."""

import os
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlencode, urlparse

from django.contrib.messages import constants as messages
from django.http import HttpRequest
from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils import timezone


BASE_DIR = Path(__file__).resolve().parent.parent.parent
PACKAGE_ROOT = BASE_DIR / "reveng_ai"
SITE_ROOT = PACKAGE_ROOT / "site"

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
    # admin
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "unfold.contrib.inlines",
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
ACCOUNT_SIGNUP_ENABLED = False
SOCIALACCOUNT_ADAPTER = "reveng_ai.ugent_provider.adapters.UGentSocialAccountAdapter"

SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_PROVIDERS = {
    "ugent": {
        "EMAIL_AUTHENTICATION": True,
        "TENANT": os.environ.get("UGENT_TENANT_ID", "organizations"),
        "VERIFIED_EMAIL": True,
    },
}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [SITE_ROOT / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            # No explicit "debug": the engine defaults to settings.DEBUG when it is built.
            # Hard-coding DEBUG captured base.py's value (True) at import time, so
            # production compiled templates with the debug lexer.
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


# https://unfoldadmin.com/docs/


def _registration_tab_link(is_confirmed: str | None) -> Callable[[HttpRequest], str]:
    """Build a Registration changelist tab link that preserves the event filter.

    Registration is normally reached pre-filtered to one event (via the
    "Registrations" button on the Event change form); toggling a status tab
    should not lose that scoping.

    :param is_confirmed: The "is_confirmed__exact" value to apply, or None for no filter.
    :returns: A callable producing the changelist URL for a given request.
    """

    def link(request: HttpRequest) -> str:
        url = reverse_lazy("admin:reveng_ai_registration_changelist")
        params = {}
        event_id = request.GET.get("event__id__exact")
        if event_id:
            params["event__id__exact"] = event_id
        if is_confirmed is not None:
            params["is_confirmed__exact"] = is_confirmed
        return f"{url}?{urlencode(params)}" if params else str(url)

    return link


UNFOLD = {
    "THEME": "light",
    "SITE_ICON": lambda request: static("logos/reveng-ai--admin.svg"),
    "SITE_HEADER": "RevEngAI",
    "SITE_TITLE": "RevEngAI",
    "DASHBOARD_CALLBACK": "reveng_ai.site.admin.dashboard.dashboard_callback",
    "SIDEBAR": {
        "command_search": True,
        "show_search": False,
        "show_all_applications": False,
        "navigation": [
            {
                "title": "Project",
                "items": [
                    {
                        "title": "Events",
                        "icon": "widgets",
                        "link": reverse_lazy("admin:reveng_ai_event_changelist"),
                    },
                    {
                        "title": "Publications",
                        "icon": "lab_profile",
                        "link": reverse_lazy("admin:reveng_ai_publication_changelist"),
                    },
                    {
                        "title": "Documents",
                        "icon": "folder_open",
                        "link": reverse_lazy("admin:reveng_ai_folder_changelist"),
                    },
                ],
            },
            {
                "title": "Website",
                "items": [
                    {
                        "title": "Contents",
                        "icon": "vertical_split",
                        "link": reverse_lazy("admin:reveng_ai_content_changelist"),
                    },
                    {
                        "title": "Blog posts",
                        "icon": "news",
                        "link": reverse_lazy("admin:reveng_ai_post_changelist"),
                    },
                ],
            },
            {
                "title": "Users & groups",
                "collapsible": True,
                "items": [
                    {
                        "title": "Users",
                        "icon": "account_circle",
                        "link": reverse_lazy("admin:reveng_ai_user_changelist"),
                    },
                    {
                        "title": "Groups",
                        "icon": "groups",
                        "link": reverse_lazy("admin:auth_group_changelist"),
                    },
                ],
            },
        ],
    },
    "TABS": [
        {
            "models": [
                "reveng_ai.event",
                "reveng_ai.place",
            ],
            "items": [
                {
                    "title": "Upcoming",
                    "link": lambda request: (
                        f"{reverse_lazy('admin:reveng_ai_event_changelist')}?end_date__gte={timezone.localdate().isoformat()}"
                    ),
                },
                {
                    "title": "Past",
                    "link": lambda request: (
                        f"{reverse_lazy('admin:reveng_ai_event_changelist')}?end_date__lt={timezone.localdate().isoformat()}"
                    ),
                },
                {
                    "title": "Venues",
                    "link": reverse_lazy("admin:reveng_ai_place_changelist"),
                },
            ],
        },
        {
            "models": ["reveng_ai.registration"],
            "items": [
                {
                    "title": "All",
                    "link": _registration_tab_link(None),
                    "active": lambda request: "is_confirmed__exact" not in request.GET,
                },
                {
                    "title": "Confirmed",
                    "link": _registration_tab_link("1"),
                },
                {
                    "title": "Not confirmed",
                    "link": _registration_tab_link("0"),
                },
            ],
        },
        {
            "page": "users",
            "models": ["reveng_ai.user"],
            "items": [
                {
                    "title": "All users",
                    "link": reverse_lazy("admin:reveng_ai_user_changelist"),
                    "active": lambda request: (
                        request.path == reverse_lazy("admin:reveng_ai_user_changelist")
                        and "is_staff__exact" not in request.GET
                    ),
                },
                {
                    "title": "Staff",
                    "link": lambda request: f"{reverse_lazy('admin:reveng_ai_user_changelist')}?is_staff__exact=1",
                },
            ],
        },
    ],
}

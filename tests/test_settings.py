"""Guards for settings whose value depends on how they are merged across environments."""

import importlib
import sys
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest
import sentry_sdk
from django.core.exceptions import ImproperlyConfigured
from django.template import EngineHandler


@pytest.mark.parametrize(("debug", "expected"), [(True, True), (False, False)])
def test_templates_engine_debug_follows_settings(debug: bool, expected: bool, settings: Any) -> None:
    """The template engine reads ``debug`` from settings, not from a literal.

    Hard-coding it in ``TEMPLATES[0]["OPTIONS"]`` froze the value at import time:
    ``base.py`` is imported while ``DEBUG`` is still ``True``, and ``production.py``
    only turns it off afterwards, so the engine kept compiling templates with the
    debug lexer in production.

    :param debug: value to set ``settings.DEBUG`` to.
    :param expected: value the engine's ``debug`` flag should end up with.
    :param settings: pytest-django settings fixture.
    """
    settings.DEBUG = debug
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": []}]

    assert EngineHandler(settings.TEMPLATES)["django"].engine.debug == expected


def _noop_init(*_args: Any, **_kwargs: Any) -> None:
    """Swallow ``sentry_sdk.init`` calls while importing settings."""


def _import_production(
    monkeypatch: pytest.MonkeyPatch,
    init: Callable[..., None] = _noop_init,
    **env: str | None,
) -> ModuleType:
    """Imports production settings with a clean environment and no Sentry client.

    :param monkeypatch: pytest monkeypatch fixture.
    :param init: replacement for ``sentry_sdk.init``; a no-op by default.
    :param env: environment overrides; None removes the variable.
    :returns: The freshly imported production settings module.
    """
    monkeypatch.setattr(sentry_sdk, "init", init)
    monkeypatch.setenv("DJANGO_SECRET_KEY", "test")
    monkeypatch.setenv("REDIS_URL", "redis://redis.example:6379")
    monkeypatch.delenv("REDIS_CACHE_DB", raising=False)
    monkeypatch.delenv("REDIS_HUEY_DB", raising=False)
    monkeypatch.delenv("SENTRY_DJANGO_DSN", raising=False)
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.delenv("DJANGO_ALLOWED_HOST", raising=False)
    monkeypatch.delenv("NOMAD_IP_http", raising=False)
    for key, value in env.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)

    module_name = "reveng_ai.settings.production"
    sys.modules.pop(module_name, None)
    try:
        return importlib.import_module(module_name)
    finally:
        sys.modules.pop(module_name, None)


def test_production_sentry_init_options_are_supported(monkeypatch: pytest.MonkeyPatch) -> None:
    """The production Sentry config must only use options SDK 3 still accepts.

    The Docker build imports production settings for real, so an option removed
    by an SDK upgrade (``enable_logs``, ``sentry_logs_level``,
    ``send_default_pii``) breaks the image build while the mocked tests stay
    green. ``_get_options`` is the SDK's own validator; it also resolves the
    ``data_collection`` defaults, so the assertions cover the privacy policy:
    unknown nested keys are ignored by the SDK and would silently fall back to
    the permissive defaults.

    :param monkeypatch: pytest monkeypatch fixture.
    """
    resolved: dict[str, Any] = {}

    def recording_init(*args: Any, **kwargs: Any) -> None:
        # The SDK's own validator: rejects options it no longer knows.
        resolved.update(sentry_sdk.client._get_options(*args, **kwargs))

    _import_production(monkeypatch, init=recording_init)
    data_collection = resolved["data_collection"]

    assert data_collection["user_info"] is False
    assert data_collection["http_bodies"] == []
    assert data_collection["queues"] is False
    assert data_collection["database_query_data"] is False
    assert data_collection["stack_frame_variables"] is False
    assert data_collection["cookies"] == {"mode": "off"}
    assert data_collection["url_query_params"] == {"mode": "off"}
    assert data_collection["http_headers"]["request"]["mode"] == "denylist"


@pytest.mark.parametrize(
    ("env", "expected_allowed", "expected_site_url"),
    [
        ({}, ("revengai.ugent.be",), "https://revengai.ugent.be"),
        ({"DJANGO_ALLOWED_HOST": ""}, ("revengai.ugent.be",), "https://revengai.ugent.be"),
        ({"DJANGO_ALLOWED_HOST": "  "}, ("revengai.ugent.be",), "https://revengai.ugent.be"),
        ({"DJANGO_ALLOWED_HOST": "example.org"}, ("example.org",), "https://example.org"),
        (
            {"DJANGO_ALLOWED_HOST": "example.org", "NOMAD_IP_http": "10.0.0.7"},
            ("example.org", "10.0.0.7"),
            "https://example.org",
        ),
    ],
)
def test_production_host_settings_follow_env(
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str | None],
    expected_allowed: tuple[str, ...],
    expected_site_url: str,
) -> None:
    """``ALLOWED_HOSTS`` and ``SITE_URL`` follow ``DJANGO_ALLOWED_HOST``.

    :param monkeypatch: pytest monkeypatch fixture.
    :param env: environment overrides for the import.
    :param expected_allowed: expected ``ALLOWED_HOSTS``.
    :param expected_site_url: expected ``SITE_URL``.
    """
    production = _import_production(monkeypatch, **env)

    assert expected_allowed == production.ALLOWED_HOSTS
    assert expected_site_url == production.SITE_URL


@pytest.mark.parametrize("value", ["https://revengai.ugent.be", "revengai.ugent.be/path"])
def test_production_rejects_a_url_as_allowed_host(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    """``DJANGO_ALLOWED_HOST`` is a hostname, not a URL.

    :param monkeypatch: pytest monkeypatch fixture.
    :param value: invalid value for the setting.
    """
    with pytest.raises(ImproperlyConfigured, match="bare hostname"):
        _import_production(monkeypatch, DJANGO_ALLOWED_HOST=value)


def test_production_caches_public_pages_for_30_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    """Public pages are cached for 30 seconds and mail comes from the project address.

    :param monkeypatch: pytest monkeypatch fixture.
    """
    production = _import_production(monkeypatch)

    assert production.CACHE_MIDDLEWARE_SECONDS == 30
    assert "django.middleware.cache.UpdateCacheMiddleware" in production.MIDDLEWARE
    assert "django.middleware.cache.FetchFromCacheMiddleware" in production.MIDDLEWARE
    assert production.DEFAULT_FROM_EMAIL == "RevEngAI <no-reply@ugent.be>"


@pytest.mark.parametrize(
    ("env", "expected_cache", "expected_huey"),
    [
        ({}, "redis://redis.example:6379/0", "redis://redis.example:6379/1"),
        (
            {"REDIS_CACHE_DB": "6", "REDIS_HUEY_DB": "7"},
            "redis://redis.example:6379/6",
            "redis://redis.example:6379/7",
        ),
        (
            {"REDIS_URL": "redis://redis.example:6379/"},
            "redis://redis.example:6379/0",
            "redis://redis.example:6379/1",
        ),
        ({"REDIS_URL": None}, "redis://localhost:6379/0", "redis://localhost:6379/1"),
    ],
)
def test_redis_databases_are_configurable(
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str | None],
    expected_cache: str,
    expected_huey: str,
) -> None:
    """The cache and huey logical DBs come from env vars, with stable defaults.

    :param monkeypatch: pytest monkeypatch fixture.
    :param env: environment overrides for the import.
    :param expected_cache: expected cache URL.
    :param expected_huey: expected huey URL.
    """
    production = _import_production(monkeypatch, **env)

    assert production.CACHES["default"]["LOCATION"] == expected_cache
    assert production.CACHES["default"]["KEY_PREFIX"] == "reveng_ai"
    assert production.HUEY["connection"]["url"] == expected_huey


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({"REDIS_CACHE_DB": "abc"}, "must be a non-negative integer"),
        ({"REDIS_HUEY_DB": "-1"}, "must be a non-negative integer"),
        ({"REDIS_CACHE_DB": "7", "REDIS_HUEY_DB": "7"}, "must differ"),
        ({"REDIS_URL": "redis://redis.example:6379/5"}, "must not include a database path"),
        ({"REDIS_URL": "http://redis.example:6379"}, "must be a redis:// or rediss:// URL"),
        ({"REDIS_URL": ""}, "must be a redis:// or rediss:// URL"),
    ],
)
def test_redis_settings_reject_invalid_config(
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str | None],
    message: str,
) -> None:
    """Invalid shared-Valkey settings fail at import instead of at first use.

    :param monkeypatch: pytest monkeypatch fixture.
    :param env: environment overrides for the import.
    :param message: expected error message fragment.
    """
    with pytest.raises(ImproperlyConfigured, match=message):
        _import_production(monkeypatch, **env)

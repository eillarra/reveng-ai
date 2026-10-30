"""Guards for settings whose value depends on how they are merged across environments."""

from typing import Any

import pytest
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

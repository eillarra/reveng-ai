"""Tests for django-for-agents integration in RevEngAI pages."""

import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from tests import EventFactory, PostFactory, PublicationFactory


@pytest.mark.django_db
class TestForAgentsHomepage:
    """Validate homepage markdown integration behavior."""

    def test_homepage_defaults_to_html(self, client):
        """Return regular HTML when markdown is not requested."""
        response = client.get(reverse("homepage"))

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/html")
        assert b"<!doctype html>" in response.content

    def test_homepage_returns_markdown_when_accept_requests_it(self, client):
        """Serve markdown when the Accept header requests text/markdown."""
        response = client.get(reverse("homepage"), HTTP_ACCEPT="text/markdown")

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/markdown")
        assert "Accept" in response.headers.get("Vary", "")

        text = response.content.decode()
        assert text.startswith("---")
        assert 'kind: "homepage"' in text

    @override_settings(DEBUG=True)
    def test_homepage_dev_toggle_forces_markdown_in_debug(self, client):
        """Force markdown in debug mode via query parameter toggle."""
        response = client.get(reverse("homepage"), {"for_agents": "1"})

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/markdown")


@pytest.mark.django_db
class TestForAgentsEvents:
    """Validate markdown integration behavior for event pages."""

    def test_event_list_returns_markdown(self, client):
        """Return markdown from the event list template when requested."""
        event = EventFactory.create(title="Agent Event")

        response = client.get(reverse("event_list"), HTTP_ACCEPT="text/markdown")

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/markdown")
        text = response.content.decode()
        assert 'kind: "events"' in text
        assert f"[{event.title}]" in text
        assert f"(http://testserver{event.get_absolute_url()})" in text

    def test_event_detail_returns_markdown(self, client):
        """Return markdown detail content from the markdown template."""
        event = EventFactory.create(title="Agent Detail Event", summary="Event summary for metadata")

        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}), HTTP_ACCEPT="text/markdown")

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/markdown")
        text = response.content.decode()
        assert 'kind: "event"' in text
        assert 'description: "Event summary for metadata"' in text
        assert f"# {event.title}" in text

    @override_settings(DEBUG=True)
    def test_event_detail_dev_toggle_forces_markdown_in_debug(self, client):
        """Force markdown on event detail in debug mode via for_agents query parameter."""
        event = EventFactory.create(title="Toggle Event")

        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}), {"for_agents": "1"})

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/markdown")


@pytest.mark.django_db
class TestForAgentsPosts:
    """Validate markdown and llms metadata for blog and publication pages."""

    def test_post_list_returns_markdown(self, client):
        post = PostFactory.create(title="Agent Post", is_published=True, published_at=timezone.now())

        response = client.get(reverse("post_list"), HTTP_ACCEPT="text/markdown")

        text = response.content.decode()
        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/markdown")
        assert 'kind: "blog"' in text
        assert f"[{post.title}](http://testserver{post.get_absolute_url()})" in text

    def test_post_detail_returns_markdown(self, client):
        post = PostFactory.create(
            title="Agent Detail Post",
            content="Post body for agents.",
            is_published=True,
            published_at=timezone.now(),
        )

        response = client.get(post.get_absolute_url(), HTTP_ACCEPT="text/markdown")

        text = response.content.decode()
        assert response.status_code == 200
        assert 'kind: "blog-post"' in text
        assert f"# {post.title}" in text
        assert post.content in text

    def test_post_detail_markdown_does_not_escape_content(self, client):
        post = PostFactory.create(
            title="Escaping",
            content="Research & development < prototypes",
            is_published=True,
            published_at=timezone.now(),
        )

        response = client.get(post.get_absolute_url(), HTTP_ACCEPT="text/markdown")

        assert "Research & development < prototypes" in response.content.decode()

    def test_publication_list_empty_markdown(self, client):
        response = client.get(reverse("publication_list"), HTTP_ACCEPT="text/markdown")

        assert "No publications listed yet." in response.content.decode()

    def test_publication_list_returns_markdown(self, client):
        publication = PublicationFactory.create(
            title="Agent Publication",
            authors="Ada Lovelace",
            doi="10.1000/agent",
            year=2026,
        )

        response = client.get(reverse("publication_list"), HTTP_ACCEPT="text/markdown")

        text = response.content.decode()
        assert response.status_code == 200
        assert 'kind: "publications"' in text
        assert publication.title in text
        assert "https://doi.org/10.1000/agent" in text

    def test_llms_txt_lists_blog_and_publications(self, client):
        response = client.get(reverse("llms_txt"))

        text = response.content.decode()
        assert "## Blog" in text
        assert "## Publications" in text
        assert "http://testserver/blog/" in text
        assert "http://testserver/publications/" in text
        assert "Published RevEngAI blog posts." in text
        assert "RevEngAI and related publications." in text


@pytest.mark.django_db
class TestLlmsTxt:
    """Validate RevEngAI llms.txt integration behavior."""

    def test_llms_txt_is_available(self, client):
        """Serve llms.txt as plain text."""
        response = client.get(reverse("llms_txt"))

        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("text/plain")

    def test_llms_txt_uses_seeded_site_name(self, client, seeded_site):
        """Use the seeded Django Site name as the document heading."""
        response = client.get(reverse("llms_txt"))

        assert response.content.startswith(b"# RevEngAI")

    def test_llms_txt_lists_public_for_agents_endpoints(self, client, db):
        """Include homepage and events pages, but not parameterized event pages."""
        event = EventFactory.create()

        response = client.get(reverse("llms_txt"))

        text = response.content.decode()
        assert "## Homepage" in text
        assert "## Events" in text
        assert "http://testserver/" in text
        assert "http://testserver/events/" in text
        assert event.get_absolute_url() not in text
        assert "http://testserver/events/{uuid}/" not in text

    def test_llms_txt_excludes_private_endpoints(self, client):
        """Exclude private and non-discovery utility pages from the generated index."""
        response = client.get(reverse("llms_txt"))

        text = response.content.decode()
        assert "http://testserver/private/" not in text
        assert "http://testserver/register/deleted/" not in text

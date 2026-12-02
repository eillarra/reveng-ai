"""Tests for public blog, publication, schema, and sitemap behavior."""

from datetime import timedelta
from urllib.parse import urlparse

import pytest
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from reveng_ai.models import File, Post, Publication, RelatedVideo
from reveng_ai.site.schemas.contents import PostSchema, PostsCollectionSchema
from reveng_ai.site.schemas.publications import PublicationSchema, PublicationsCollectionSchema
from reveng_ai.site.sitemaps.events import EventsSitemap
from reveng_ai.site.sitemaps.pages import PagesSitemap
from reveng_ai.site.templatetags.schema_tags import schema_to_json
from tests import CommentFactory, ContentFactory, EventFactory, PostFactory, PublicationFactory, VideoFactory


@pytest.mark.django_db
class TestPostViews:
    """Tests for public blog routes."""

    def test_post_list_shows_only_published_posts_newest_first(self, client):
        now = timezone.now()
        newer = PostFactory.create(title="Newest Post", is_published=True, published_at=now)
        older = PostFactory.create(title="Older Post", is_published=True, published_at=now - timedelta(days=1))
        PostFactory.create(title="Draft Post", is_published=False)

        response = client.get(reverse("post_list"))

        body = response.content.decode()
        assert response.status_code == 200
        assert body.index(newer.title) < body.index(older.title)
        assert "Draft Post" not in body

    def test_post_list_shows_empty_message(self, client):
        response = client.get(reverse("post_list"))

        assert b"No posts published yet." in response.content

    def test_post_detail_uses_pk_regardless_of_slug(self, client):
        post = PostFactory.create(is_published=True, published_at=timezone.now())

        response = client.get(reverse("post_detail", kwargs={"pk": post.pk, "slug": "not-the-real-slug"}))

        assert response.status_code == 200
        assert post.title.encode() in response.content

    def test_post_detail_404_for_unpublished_post(self, client):
        post = PostFactory.create(is_published=False)

        response = client.get(post.get_absolute_url())

        assert response.status_code == 404

    def test_post_redirect_is_permanent(self, client):
        post = PostFactory.create(is_published=True, published_at=timezone.now())

        response = client.get(post.get_permanent_id_url())

        assert response.status_code == 301
        assert response.headers["Location"] == post.get_absolute_url()

    def test_post_detail_includes_schema_json(self, client):
        post = PostFactory.create(
            is_published=True,
            published_at=timezone.now(),
            title="Schema Post",
            content="Description text for schema output.",
        )

        response = client.get(post.get_absolute_url())

        assert response.status_code == 200
        assert post.title.encode() in response.content
        assert post.content.encode() in response.content
        assert b"application/ld+json" in response.content
        assert b"BlogPosting" in response.content
        assert response.context["schema"]["@graph"][0]["@type"] == "BlogPosting"

    def test_post_detail_hides_private_videos_and_uses_file_basename(self, client):
        post = PostFactory.create(is_published=True, published_at=timezone.now())
        content_type = ContentType.objects.get_for_model(post)
        public_video = VideoFactory.create(title="Alpha Video", is_public=True)
        second_public_video = VideoFactory.create(title="Beta Video", is_public=True)
        private_video = VideoFactory.create(title="Private Video", is_public=False)
        RelatedVideo.objects.create(content_type=content_type, object_id=post.pk, video=public_video, position=1)
        RelatedVideo.objects.create(content_type=content_type, object_id=post.pk, video=second_public_video, position=2)
        RelatedVideo.objects.create(content_type=content_type, object_id=post.pk, video=private_video)
        File.objects.create(
            content_type=content_type,
            object_id=post.pk,
            file="12/34/report-abc.pdf",
            label="",
            is_public=True,
        )

        response = client.get(post.get_absolute_url())

        assert response.status_code == 200
        content = response.content.decode()
        assert content.index("Alpha Video") < content.index("Beta Video")
        assert "Private Video" not in content
        assert ">report-abc.pdf</a>" in content
        assert ">12/34/report-abc.pdf</a>" not in content

    def test_post_list_includes_schema_json(self, client):
        PostFactory.create(is_published=True, published_at=timezone.now())

        response = client.get(reverse("post_list"))

        assert response.status_code == 200
        assert b"application/ld+json" in response.content
        assert b"ItemList" in response.content
        assert response.context["schema"]["@graph"][1]["@type"] == "ItemList"


@pytest.mark.django_db
class TestPublicationViews:
    """Tests for publication list behavior."""

    def test_publication_list_groups_own_and_external_publications(self, client):
        own_publication = PublicationFactory.create(title="Own Publication", is_own=True)
        external_publication = PublicationFactory.create(title="External Publication", is_own=False)

        response = client.get(reverse("publication_list"))

        assert response.status_code == 200
        assert own_publication.title.encode() in response.content
        assert external_publication.title.encode() in response.content
        assert list(response.context["own_publications"]) == [own_publication]
        assert list(response.context["external_publications"]) == [external_publication]

    def test_publication_list_orders_by_year_then_title(self, client):
        zeta = PublicationFactory.create(title="Zeta", year=2023, is_own=True)
        alpha = PublicationFactory.create(title="Alpha", year=2024, is_own=True)
        beta = PublicationFactory.create(title="Beta", year=2024, is_own=False)

        response = client.get(reverse("publication_list"))

        assert list(response.context["own_publications"]) == [alpha, zeta]
        assert list(response.context["external_publications"]) == [beta]

    def test_publication_list_links_doi_before_full_text(self, client):
        PublicationFactory.create(title="DOI Paper", doi="10.1000/example", url="https://example.com/doi-paper")
        PublicationFactory.create(title="URL Paper", doi="", url="https://example.com/url-paper")
        PublicationFactory.create(title="No Link Paper", doi="", url="")

        response = client.get(reverse("publication_list"))

        body = response.content.decode()
        assert 'href="https://doi.org/10.1000/example"' in body
        assert ">DOI</a>" in body
        assert 'href="https://example.com/url-paper"' in body
        assert ">Full text</a>" in body
        assert 'href="https://example.com/doi-paper"' not in body

    def test_publication_comments_are_not_public(self, client):
        publication = PublicationFactory.create()
        CommentFactory.create(content_object=publication, body="Internal review note")

        response = client.get(reverse("publication_list"))

        assert b"Internal review note" not in response.content

    def test_publication_list_shows_empty_message(self, client):
        response = client.get(reverse("publication_list"))

        assert b"No publications listed yet." in response.content

    def test_publication_list_includes_schema_json(self, client):
        PublicationFactory.create(title="Schema Publication", is_own=True)

        response = client.get(reverse("publication_list"))

        assert response.status_code == 200
        assert b"application/ld+json" in response.content
        assert b"ScholarlyArticle" in response.content
        assert response.context["schema"]["@graph"][1]["@type"] == "ItemList"


@pytest.mark.django_db
class TestPublicSchemas:
    """Tests for blog and publication JSON-LD serializers."""

    def test_post_schema_graph_includes_author_description_and_date(self):
        post = PostFactory.create(
            is_published=True,
            published_at=timezone.now(),
            title="Schema Post",
            content="Description text for schema output.",
        )
        request = RequestFactory().get(post.get_absolute_url())

        graph = PostSchema(request, post).to_graph()

        expected_author = post.author.get_full_name() or post.author.username
        blog_posting = graph["@graph"][0]
        assert blog_posting["headline"] == post.title
        assert blog_posting["author"]["name"] == expected_author
        assert blog_posting["description"] == post.content
        assert blog_posting["datePublished"] == post.published_at.isoformat()

    def test_posts_collection_schema_lists_published_posts(self):
        post = PostFactory.create(is_published=True, published_at=timezone.now())
        request = RequestFactory().get(reverse("post_list"))

        graph = PostsCollectionSchema(request).to_graph({}, posts=Post.objects.filter(pk=post.pk))

        item_list = graph["@graph"][1]
        assert item_list["numberOfItems"] == 1
        assert item_list["itemListElement"][0]["item"]["name"] == post.title

    def test_schema_filter_escapes_script_breakout(self):
        payload = schema_to_json({"name": "</script><script>alert(1)</script>"})

        assert "</script>" not in payload
        assert "\\u003c/script\\u003e" in payload

    def test_publication_schema_prefers_doi_and_adds_abstract(self):
        publication = PublicationFactory.create(
            title="Schema Publication",
            authors="Ada Lovelace, Grace Hopper",
            doi="10.1000/example",
            abstract="Abstract body",
            venue="Test Journal",
            year=2025,
        )
        request = RequestFactory().get(reverse("publication_list"))

        graph = PublicationSchema(request, publication).to_graph()

        article = graph["@graph"][0]
        assert article["url"] == publication.doi_url
        assert article["identifier"]["value"] == publication.doi
        assert article["description"] == publication.abstract
        assert article["author"][0]["name"] == "Ada Lovelace"

    def test_publication_schema_falls_back_to_plain_url(self):
        publication = PublicationFactory.create(doi="", url="https://example.com/paper")
        request = RequestFactory().get(reverse("publication_list"))

        graph = PublicationSchema(request, publication).to_graph()

        article = graph["@graph"][0]
        assert article["url"] == publication.url
        assert "identifier" not in article

    def test_publications_collection_schema_combines_both_sets(self):
        own_publication = PublicationFactory.create(title="Own Publication", is_own=True)
        external_publication = PublicationFactory.create(title="External Publication", is_own=False)
        request = RequestFactory().get(reverse("publication_list"))

        graph = PublicationsCollectionSchema(request).to_graph(
            {},
            own_publications=Publication.objects.filter(pk=own_publication.pk),
            external_publications=Publication.objects.filter(pk=external_publication.pk),
        )

        item_list = graph["@graph"][1]
        assert item_list["numberOfItems"] == 2
        names = [item["item"]["name"] for item in item_list["itemListElement"]]
        assert names == [own_publication.title, external_publication.title]


@pytest.mark.django_db
class TestSiteContent:
    """Tests for staff-editable page copy and project identity."""

    def test_homepage_uses_content_title_intro_and_footer_name(self, client):
        ContentFactory.create(key="reveng_ai.alternateName", value="REAI")
        ContentFactory.create(key="reveng_ai.name", value="Custom Project Name")
        ContentFactory.create(key="homepage.intro", value="**Hello** from the homepage intro")

        response = client.get(reverse("homepage"))

        body = response.content.decode()
        assert "<title>REAI</title>" in body
        assert "<strong>Hello</strong> from the homepage intro" in body
        assert "Custom Project Name" in body

    def test_homepage_uses_default_identity_when_content_is_missing(self, client):
        response = client.get(reverse("homepage"))

        body = response.content.decode()
        assert "<title>RevEngAI</title>" in body
        assert "Reverse Engineering in the age of AI" in body


@pytest.mark.django_db
class TestRobotsTxt:
    """Tests for the crawler rules served at /robots.txt."""

    def test_robots_txt_serves_current_rules(self, client, settings):
        settings.SITE_URL = "https://revengai.ugent.be"

        response = client.get("/robots.txt")

        body = response.content.decode()
        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/plain")
        assert "Disallow: /admin/" in body
        assert "Disallow: /u/" in body
        assert "Sitemap: https://revengai.ugent.be/sitemap.xml" in body
        assert "www.reveng-ai.be" not in body


@pytest.mark.django_db
class TestSitemapBehavior:
    """Tests for sitemap helper classes and rendered endpoints."""

    def test_pages_sitemap_location(self):
        sitemap = PagesSitemap()

        assert sitemap.items() == ["homepage"]
        assert sitemap.location("homepage") == reverse("homepage")

    def test_events_sitemap_uses_event_urls_and_last_modified(self):
        event = EventFactory.create()
        sitemap = EventsSitemap()

        assert list(sitemap.items()) == [event]
        assert sitemap.location(event) == event.get_absolute_url()
        assert sitemap.lastmod(event) == event.updated_at

    def test_sitemap_endpoints_render(self, client, seeded_site):
        event = EventFactory.create()

        index_response = client.get(reverse("django.contrib.sitemaps.views.index"))
        section_response = client.get("/sitemap-pages.xml")
        events_response = client.get("/sitemap-events.xml")

        assert index_response.status_code == 200
        assert section_response.status_code == 200
        assert events_response.status_code == 200
        assert b"sitemap-pages.xml" in index_response.content
        assert event.get_absolute_url().encode() in events_response.content
        site_url = settings.SITE_URL.strip()
        domain = urlparse(site_url if "://" in site_url else f"//{site_url.removeprefix('//')}").netloc
        assert any(
            f"<loc>{scheme}://{domain}/</loc>".encode() in section_response.content for scheme in ("http", "https")
        )

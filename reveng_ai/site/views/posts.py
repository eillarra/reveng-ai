"""Blog post views."""

from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View

from reveng_ai.models import Post
from reveng_ai.services.session_files import get_file_display_name
from reveng_ai.site.schemas.contents import PostSchema, PostsCollectionSchema

from .base import WebView


class PostListView(WebView):
    """Public list of all published blog posts."""

    template_name = "posts/list.html"
    page_title = "Blog — RevEngAI"
    schema_class = PostsCollectionSchema
    llms_kind = "Blog"
    llms_description = "Published RevEngAI blog posts."
    llms_priority = 30

    def get_agent_metadata(self, request: HttpRequest, context: dict[str, Any]) -> dict[str, str]:
        """Build post-list metadata for markdown frontmatter.

        :param request: The incoming HTTP request.
        :param context: Context dictionary for the current response.
        :returns: Metadata dictionary for agent-oriented outputs.
        """
        metadata = super().get_agent_metadata(request, context)
        metadata["kind"] = "blog"
        metadata.setdefault("description", self.llms_description)
        return metadata

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render the post list page.

        :param request: The incoming HTTP request.
        :returns: Rendered response with all published posts.
        """
        posts = Post.objects.filter(is_published=True).select_related("author")
        return self.render(request, {"posts": posts}, posts=posts)


class PostDetailView(WebView):
    """Public detail page for a single published blog post."""

    template_name = "posts/detail.html"
    include_in_llms = False
    llms_kind = "Blog"
    llms_description = "RevEngAI blog post."
    llms_priority = 31

    def get_agent_metadata(self, request: HttpRequest, context: dict[str, Any]) -> dict[str, str]:
        """Build post-detail metadata for markdown frontmatter.

        :param request: The incoming HTTP request.
        :param context: Context dictionary for the current response.
        :returns: Metadata dictionary for agent-oriented outputs.
        """
        metadata = super().get_agent_metadata(request, context)
        metadata["kind"] = "blog-post"
        post = context.get("post")

        if isinstance(post, Post):
            metadata["title"] = post.title
            if post.content:
                metadata["description"] = post.content[:200]

        return metadata

    def get(self, request: HttpRequest, pk: int, slug: str) -> HttpResponse:
        """Render a single post detail page.

        :param request: The incoming HTTP request.
        :param pk: The primary key of the post.
        :param slug: The slug of the post (decorative, lookup is by PK).
        :returns: Rendered response with post content.
        """
        post = get_object_or_404(
            Post.objects.select_related("author"),
            pk=pk,
            is_published=True,
        )
        public_files = list(post.rel_files.filter(is_public=True))
        for file_obj in public_files:
            file_obj.display_name = get_file_display_name(file_obj)
        public_videos = post.rel_videos.filter(video__is_public=True).select_related("video")
        return self.render(
            request,
            {
                "post": post,
                "public_files": public_files,
                "public_videos": public_videos,
                "page_title": f"{post.title} — RevEngAI",
            },
            post=post,
        )

    def get_schema(self, request: HttpRequest, **kwargs: Any) -> dict[str, Any] | None:
        """Build the BlogPosting schema for the current post.

        :param request: The incoming HTTP request.
        :returns: JSON-LD graph for the post.
        """
        post = kwargs.get("post")
        if not isinstance(post, Post):
            return None
        return PostSchema(request, post).to_graph()

    def get_page_title(self) -> str:
        """Return a generic fallback title (overridden per post in get()).

        :returns: Generic blog page title.
        """
        return "Blog — RevEngAI"


class PostRedirectView(View):
    """Redirect from PK-only URL to the current canonical PK+slug URL."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Redirect to the canonical post URL for the given PK.

        :param request: The incoming HTTP request.
        :param pk: The primary key of the post.
        :returns: Permanent redirect to the canonical post URL.
        """
        post = get_object_or_404(Post, pk=pk, is_published=True)
        return redirect(post.get_absolute_url(), permanent=True)

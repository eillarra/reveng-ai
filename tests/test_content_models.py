"""Tests for Post, Video, Publication, Folder, Comment, and File models."""

from unittest.mock import patch

import pytest
from django.contrib.auth.models import AnonymousUser, Group
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError

from reveng_ai.models import Folder
from reveng_ai.models.rel.files import File, get_upload_path
from tests import (
    CommentFactory,
    FolderFactory,
    PostFactory,
    PublicationFactory,
    RegistrationFactory,
    SessionFactory,
    UserFactory,
    VideoFactory,
)


@pytest.mark.django_db
class TestVideoModel:
    """Tests for the Video model."""

    def test_str_returns_title(self):
        video = VideoFactory.create(title="Intro to RevEngAI")
        assert str(video) == "Intro to RevEngAI"

    def test_default_is_public(self):
        video = VideoFactory.create()
        assert video.is_public is True

    def test_uuid_is_set(self):
        video = VideoFactory.create()
        assert video.uuid is not None


@pytest.mark.django_db
class TestPostModel:
    """Tests for the Post model."""

    def test_str_returns_title(self):
        post = PostFactory.create(title="Hello World")
        assert str(post) == "Hello World"

    def test_slug_is_auto_generated_from_title(self):
        post = PostFactory.create(title="My First Post")
        assert post.slug == "my-first-post"

    def test_explicit_slug_is_not_overwritten(self):
        post = PostFactory.create(title="My Post", slug="custom-slug")
        assert post.slug == "custom-slug"

    def test_default_not_published(self):
        post = PostFactory.create()
        assert post.is_published is False

    def test_author_fk(self):
        author = UserFactory.create()
        post = PostFactory.create(author=author)
        assert post.author == author


@pytest.mark.django_db
class TestPublicationModel:
    """Tests for the Publication model."""

    def test_str_includes_year(self):
        pub = PublicationFactory.create(title="A Paper", year=2024)
        assert str(pub) == "A Paper (2024)"

    def test_str_without_year(self):
        pub = PublicationFactory.create(title="A Paper", year=None)
        assert str(pub) == "A Paper"

    def test_doi_url_returns_none_when_no_doi(self):
        pub = PublicationFactory.create(doi="")
        assert pub.doi_url is None

    def test_doi_url_constructs_resolver_url(self):
        pub = PublicationFactory.create(doi="10.1145/1234.5678")
        assert pub.doi_url == "https://doi.org/10.1145/1234.5678"

    def test_default_is_not_own(self):
        pub = PublicationFactory.create()
        assert pub.is_own is False


@pytest.mark.django_db
class TestFolderModel:
    """Tests for the Folder model."""

    def test_str_returns_name(self):
        folder = FolderFactory.create(name="Reports")
        assert str(folder) == "Reports"

    def test_str_with_parent_shows_hierarchy(self):
        parent = FolderFactory.create(name="Partners")
        child = FolderFactory.create(name="Ghent University", parent=parent)
        assert str(child) == "Partners / Ghent University"

    def test_default_not_public(self):
        folder = FolderFactory.create()
        assert folder.is_public is False

    def test_subfolders_reverse_relation(self):
        parent = FolderFactory.create(name="Root")
        FolderFactory.create(name="Child A", parent=parent)
        FolderFactory.create(name="Child B", parent=parent)
        assert parent.subfolders.count() == 2

    def test_deleting_parent_cascades_to_children(self):
        parent = FolderFactory.create()
        FolderFactory.create(parent=parent)
        parent_pk = parent.pk
        parent.delete()
        assert not Folder.objects.filter(pk=parent_pk).exists()

    def test_folder_rejects_itself_as_parent(self):
        folder = FolderFactory.create()
        folder.parent = folder

        with pytest.raises(ValidationError) as exc_info:
            folder.full_clean()

        assert "parent" in exc_info.value.message_dict

    def test_folder_rejects_descendant_as_parent(self):
        parent = FolderFactory.create()
        child = FolderFactory.create(parent=parent)
        parent.parent = child

        with pytest.raises(ValidationError) as exc_info:
            parent.full_clean()

        assert "parent" in exc_info.value.message_dict


@pytest.mark.django_db
class TestCommentModel:
    """Tests for the generic Comment model."""

    def test_comment_can_be_attached_to_publication(self):
        pub = PublicationFactory.create()
        comment = CommentFactory.create(content_object=pub)
        assert comment.content_object == pub

    def test_comment_can_be_attached_to_post(self):
        post = PostFactory.create()
        comment = CommentFactory.create(content_object=post)
        assert comment.content_object == post

    def test_rel_comments_returns_publication_comments(self):
        pub = PublicationFactory.create()
        CommentFactory.create(content_object=pub)
        CommentFactory.create(content_object=pub)
        assert pub.rel_comments.count() == 2

    def test_comments_from_different_objects_are_isolated(self):
        pub_a = PublicationFactory.create()
        pub_b = PublicationFactory.create()
        CommentFactory.create(content_object=pub_a)
        assert pub_b.rel_comments.count() == 0

    def test_str_mentions_author_and_object(self):
        author = UserFactory.create(username="alice")
        pub = PublicationFactory.create(title="Some Paper")
        comment = CommentFactory.create(content_object=pub, author=author)
        assert "alice" in str(comment)


@pytest.mark.django_db
class TestFileModel:
    """Tests for the generic File model and get_upload_path helper."""

    def _make_file_instance(self, is_public: bool = False) -> File:
        """Build an unsaved File instance attached to a Publication."""
        pub = PublicationFactory.create()
        ct = ContentType.objects.get_for_model(pub)
        instance = File(content_type=ct, object_id=pub.pk, is_public=is_public)
        return instance

    # --- get_upload_path ---

    def test_upload_path_is_independent_of_visibility(self):
        instance = self._make_file_instance(is_public=True)
        path = get_upload_path(instance, "report.pdf")
        assert path.startswith(f"{instance.content_type_id}/{instance.object_id}/")

        private_instance = self._make_file_instance(is_public=False)
        private_path = get_upload_path(private_instance, "report.pdf")
        assert private_path.startswith(f"{private_instance.content_type_id}/{private_instance.object_id}/")

    def test_upload_path_falls_back_to_file_for_non_ascii_name(self):
        instance = self._make_file_instance()
        path = get_upload_path(instance, "日本語.pdf")
        assert "/file-" in path

    def test_upload_path_preserves_lowercased_extension(self):
        instance = self._make_file_instance()
        path = get_upload_path(instance, "Photo.JPG")
        assert path.endswith(".jpg")

    def test_upload_path_handles_filename_with_no_extension(self):
        instance = self._make_file_instance()
        path = get_upload_path(instance, "README")
        # No dot in the final filename segment
        assert not path.split("/")[-1].endswith(".")

    # --- File.__str__ ---

    def test_str_returns_label_when_set(self):
        instance = self._make_file_instance()
        instance.label = "Annual Report"
        instance.file.name = "private/1/1/report.pdf"
        assert str(instance) == "Annual Report"

    def test_str_falls_back_to_filename_when_no_label(self):
        instance = self._make_file_instance()
        instance.label = ""
        instance.file.name = "1/1/report.pdf"
        assert str(instance) == "1/1/report.pdf"

    def test_url_uses_media_proxy_path(self):
        pub = PublicationFactory.create()
        ct = ContentType.objects.get_for_model(pub)
        file_obj = File.objects.create(content_type=ct, object_id=pub.pk, file="1/1/report.pdf")

        assert file_obj.url == "/files/1/1/report.pdf"

    # --- is_accessible_by_user ---

    def test_public_file_is_accessible_by_anonymous(self):
        instance = self._make_file_instance(is_public=True)
        anon = AnonymousUser()
        assert instance.is_accessible_by_user(anon) is True

    def test_private_file_is_not_accessible_by_anonymous(self):
        instance = self._make_file_instance(is_public=False)
        anon = AnonymousUser()
        assert instance.is_accessible_by_user(anon) is False

    def test_private_file_is_not_accessible_by_staff_without_group(self):
        instance = self._make_file_instance(is_public=False)
        staff = UserFactory.create(is_staff=True)
        assert instance.is_accessible_by_user(staff) is False

    def test_private_file_is_not_accessible_by_authenticated_non_staff(self):
        instance = self._make_file_instance(is_public=False)
        user = UserFactory.create()
        assert instance.is_accessible_by_user(user) is False

    def test_private_file_with_allowed_group_is_accessible_to_group_member(self):
        pub = PublicationFactory.create()
        ct = ContentType.objects.get_for_model(pub)
        file_obj = File.objects.create(content_type=ct, object_id=pub.pk, file="private/1/1/group.pdf")
        support_group = Group.objects.create(name="Support Group")
        file_obj.allowed_groups.add(support_group)

        user = UserFactory.create()
        user.groups.add(support_group)

        assert file_obj.is_accessible_by_user(user) is True

    def test_private_file_with_allowed_group_blocks_non_member(self):
        pub = PublicationFactory.create()
        ct = ContentType.objects.get_for_model(pub)
        file_obj = File.objects.create(content_type=ct, object_id=pub.pk, file="private/1/1/group.pdf")
        support_group = Group.objects.create(name="Support Group")
        file_obj.allowed_groups.add(support_group)

        user = UserFactory.create()

        assert file_obj.is_accessible_by_user(user) is False

    def test_private_file_inherits_folder_groups_when_file_has_no_groups(self):
        folder = FolderFactory.create(is_public=False)
        support_group = Group.objects.create(name="Support Group")
        folder.allowed_groups.add(support_group)

        ct = ContentType.objects.get_for_model(folder)
        file_obj = File.objects.create(content_type=ct, object_id=folder.pk, file="private/1/1/inherited.pdf")

        user = UserFactory.create()
        user.groups.add(support_group)

        assert file_obj.is_accessible_by_user(user) is True

    def test_file_groups_override_folder_groups_when_present(self):
        folder = FolderFactory.create(is_public=False)
        folder_group = Group.objects.create(name="Folder Group")
        file_group = Group.objects.create(name="File Group")
        folder.allowed_groups.add(folder_group)

        ct = ContentType.objects.get_for_model(folder)
        file_obj = File.objects.create(content_type=ct, object_id=folder.pk, file="private/1/1/override.pdf")
        file_obj.allowed_groups.add(file_group)

        folder_member = UserFactory.create()
        folder_member.groups.add(folder_group)
        file_member = UserFactory.create()
        file_member.groups.add(file_group)

        assert file_obj.is_accessible_by_user(folder_member) is False
        assert file_obj.is_accessible_by_user(file_member) is True

    def test_private_session_file_is_accessible_to_confirmed_session_participant(self):
        session = SessionFactory.create()
        ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(content_type=ct, object_id=session.pk, file="1/1/session.pdf", is_public=False)

        user = UserFactory.create(email="participant@example.com")
        RegistrationFactory.create(
            event=session.event, email=user.email, is_confirmed=True, has_spot=True
        ).sessions.add(session)

        assert file_obj.is_accessible_by_user(user) is True

    def test_private_session_file_blocks_non_participant(self):
        session = SessionFactory.create()
        ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(content_type=ct, object_id=session.pk, file="1/1/session.pdf", is_public=False)

        user = UserFactory.create(email="outsider@example.com")

        assert file_obj.is_accessible_by_user(user) is False

    def test_private_session_file_allows_participant_even_with_file_group_override(self):
        session = SessionFactory.create()
        ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(content_type=ct, object_id=session.pk, file="1/1/session.pdf", is_public=False)
        support_group = Group.objects.create(name="Support Group")
        file_obj.allowed_groups.add(support_group)

        user = UserFactory.create(email="participant@example.com")
        RegistrationFactory.create(
            event=session.event, email=user.email, is_confirmed=True, has_spot=True
        ).sessions.add(session)

        assert file_obj.is_accessible_by_user(user) is True

    def test_private_session_file_is_accessible_to_project_support_group_without_registration(self):
        session = SessionFactory.create()
        ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(content_type=ct, object_id=session.pk, file="1/1/session.pdf", is_public=False)

        support_group = Group.objects.create(name="Project Support Group")
        user = UserFactory.create(email="support@example.com")
        user.groups.add(support_group)

        assert file_obj.is_accessible_by_user(user) is True

    def test_support_group_name_match_is_case_insensitive(self):
        session = SessionFactory.create()
        ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(content_type=ct, object_id=session.pk, file="1/1/session.pdf", is_public=False)

        support_group = Group.objects.create(name="project support group")
        user = UserFactory.create(email="support@example.com")
        user.groups.add(support_group)

        assert file_obj.is_accessible_by_user(user) is True

    # --- post_delete signal ---

    def test_s3_object_is_deleted_when_file_record_is_deleted(self, django_capture_on_commit_callbacks):
        pub = PublicationFactory.create()
        ct = ContentType.objects.get_for_model(pub)
        # Use a non-empty name so the signal has something to pass to delete_s3_object.
        file_obj = File.objects.create(content_type=ct, object_id=pub.pk, file="private/1/1/dummy.pdf")

        with (
            patch("reveng_ai.models.rel.files.delete_s3_object") as mock_delete,
            django_capture_on_commit_callbacks(execute=True),
        ):
            file_obj.delete()
        mock_delete.assert_called_once_with("private/1/1/dummy.pdf")

    def test_s3_deletion_failure_is_swallowed_gracefully(self, django_capture_on_commit_callbacks):
        pub = PublicationFactory.create()
        ct = ContentType.objects.get_for_model(pub)
        file_obj = File.objects.create(content_type=ct, object_id=pub.pk, file="private/1/1/dummy.pdf")
        with (
            patch("reveng_ai.models.rel.files.delete_s3_object", side_effect=Exception("S3 down")),
            django_capture_on_commit_callbacks(execute=True),
        ):
            # Should not raise.
            file_obj.delete()

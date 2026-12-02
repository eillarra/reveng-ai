"""Authentication URL and private area access tests."""

from datetime import date
from types import SimpleNamespace

import pytest
from allauth.socialaccount.models import SocialApp
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.test import RequestFactory
from django.urls import reverse

from reveng_ai.models import File, User
from reveng_ai.ugent_provider.adapters import UGentSocialAccountAdapter
from tests._factories import EventFactory, FolderFactory, SessionFactory, UserFactory


@pytest.mark.django_db
class TestPrivateArea:
    """Tests for private area and auth URL wiring."""

    def test_account_login_route_is_available(self, client):
        """The allauth login route should be exposed under /u/."""
        response = client.get(reverse("account_login"))
        assert response.status_code == 200
        assert b"Continue with UGent" in response.content

    def test_account_logout_route_uses_site_styled_page(self, client):
        """Logout page should render the local template with site styling."""
        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("account_logout"))

        assert response.status_code == 200
        assert b"Do you want to sign out from RevEngAI?" in response.content

    def test_self_service_signup_is_closed(self, client):
        response = client.post(
            reverse("account_signup"),
            {
                "email": "new@example.com",
                "password1": "a-very-secret-pass",
                "password2": "a-very-secret-pass",
            },
        )

        assert response.status_code == 200
        assert not User.objects.filter(email="new@example.com").exists()

    def test_social_adapter_allows_only_ugent_signup(self):
        adapter = UGentSocialAccountAdapter()
        request = RequestFactory().get("/")

        assert adapter.is_open_for_signup(request, SimpleNamespace(provider="ugent")) is True
        assert adapter.is_open_for_signup(request, SimpleNamespace(provider="microsoft")) is False

    def test_private_area_redirects_anonymous_users(self, client):
        """Anonymous visitors should be redirected to login."""
        response = client.get(reverse("private_area"))

        assert response.status_code == 302
        assert reverse("account_login") in response["Location"]

    def test_private_area_is_accessible_when_authenticated(self, client):
        """Logged-in users should be able to open the private area."""
        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_area"))

        assert response.status_code == 200
        assert b"Private Area" in response.content
        assert "no-cache" in response["Cache-Control"]

    def test_ugent_provider_login_page_uses_site_template(self, client):
        """The social provider login confirmation page should use project styling."""
        site = Site.objects.get_current()
        app = SocialApp.objects.create(
            provider="ugent",
            name="UGent OAuth",
            client_id="test-client-id",
            secret="test-secret",
        )
        app.sites.add(site)

        response = client.get("/u/ugent/login/")

        assert response.status_code == 200
        assert b"Sign in with UGent" in response.content
        assert b"Continue" in response.content

    def test_private_area_lists_only_accessible_top_level_folders(self, client):
        """Private area should list only root folders visible for the user."""
        group_a = Group.objects.create(name="Support Group")
        group_b = Group.objects.create(name="Other Group")

        visible_folder = FolderFactory.create(name="Visible Folder")
        visible_folder.allowed_groups.add(group_a)
        hidden_folder = FolderFactory.create(name="Hidden Folder")
        hidden_folder.allowed_groups.add(group_b)

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(group_a)
        client.force_login(user)

        response = client.get(reverse("private_area"))

        assert response.status_code == 200
        assert b"Visible Folder" in response.content
        assert b"Hidden Folder" not in response.content
        assert reverse("private_events").encode() in response.content

    def test_private_area_lists_folders_alphabetically_with_events(self, client):
        group = Group.objects.create(name="Members")
        zeta = FolderFactory.create(name="Zeta Folder")
        zeta.allowed_groups.add(group)
        alpha = FolderFactory.create(name="Alpha Folder")
        alpha.allowed_groups.add(group)

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(group)
        client.force_login(user)

        response = client.get(reverse("private_area"))

        body = response.content.decode()
        events_link = f'href="{reverse("private_events")}">Events</a>'
        assert body.index(f'href="{reverse("private_folder", kwargs={"uuid": alpha.uuid})}"') < body.index(events_link)
        assert body.index(events_link) < body.index(f'href="{reverse("private_folder", kwargs={"uuid": zeta.uuid})}"')

    def test_private_folder_view_denies_unauthorized_user(self, client):
        """Private folder route should return 403 when user lacks folder access."""
        allowed_group = Group.objects.create(name="Allowed Group")
        folder = FolderFactory.create(name="Restricted Folder")
        folder.allowed_groups.add(allowed_group)

        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": folder.uuid}))

        assert response.status_code == 403

    def test_private_folder_without_groups_is_denied(self, client):
        """A private folder with no groups is accessible to nobody."""
        folder = FolderFactory.create(name="Ungrouped Folder")
        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": folder.uuid}))

        assert response.status_code == 403

    def test_private_folder_unknown_returns_404(self, client):
        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": "00000000-0000-0000-0000-000000000000"}))

        assert response.status_code == 404

    def test_private_folder_view_shows_accessible_files_and_subfolders(self, client):
        """Private folder route should filter child folders and files by access."""
        folder_group = Group.objects.create(name="Folder Group")
        file_group = Group.objects.create(name="File Group")
        other_group = Group.objects.create(name="Other Group")

        parent = FolderFactory.create(name="Parent Folder")
        parent.allowed_groups.add(folder_group)

        visible_subfolder = FolderFactory.create(name="Visible Subfolder", parent=parent)
        visible_subfolder.allowed_groups.add(folder_group)
        hidden_subfolder = FolderFactory.create(name="Hidden Subfolder", parent=parent)
        hidden_subfolder.allowed_groups.add(other_group)

        content_type = ContentType.objects.get_for_model(parent)
        File.objects.create(
            content_type=content_type,
            object_id=parent.pk,
            file="1/1/inherited.pdf",
            label="Inherited File",
            is_public=False,
        )
        restricted_file = File.objects.create(
            content_type=content_type,
            object_id=parent.pk,
            file="1/1/restricted.pdf",
            label="Restricted File",
            is_public=False,
        )
        restricted_file.allowed_groups.add(file_group)

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(folder_group)
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": parent.uuid}))

        assert response.status_code == 200
        assert b"Visible Subfolder" in response.content
        assert b"Hidden Subfolder" not in response.content
        assert b"Inherited File" in response.content
        assert b"Restricted File" not in response.content

    def test_private_folder_view_shows_simple_breadcrumbs(self, client):
        """Private folder view should render a parent-to-child breadcrumb path."""
        folder_group = Group.objects.create(name="Folder Group")
        parent = FolderFactory.create(name="Parent Folder")
        parent.allowed_groups.add(folder_group)
        child = FolderFactory.create(name="Child Folder", parent=parent)
        child.allowed_groups.add(folder_group)

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(folder_group)
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": child.uuid}))

        assert response.status_code == 200
        assert b"Private area" in response.content
        assert b"Parent Folder" in response.content
        assert b"Child Folder" in response.content
        assert "no-cache" in response["Cache-Control"]

    def test_private_folder_shows_description_and_public_badge(self, client):
        group = Group.objects.create(name="Folder Group")
        folder = FolderFactory.create(name="Shared Folder", description="Documents for partners", is_public=False)
        folder.allowed_groups.add(group)
        File.objects.create(
            content_type=ContentType.objects.get_for_model(folder),
            object_id=folder.pk,
            file="1/1/public.pdf",
            label="Public File",
            is_public=True,
        )

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(group)
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": folder.uuid}))

        body = response.content.decode()
        assert "Documents for partners" in body
        assert "Public File" in body
        assert "Public" in body

    def test_private_folder_shows_empty_message(self, client):
        group = Group.objects.create(name="Folder Group")
        folder = FolderFactory.create(name="Empty Folder")
        folder.allowed_groups.add(group)

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(group)
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": folder.uuid}))

        assert b"No files or subfolders available in this folder." in response.content

    def test_private_folder_view_skips_hidden_ancestors_in_breadcrumbs(self, client):
        """Ancestors the user cannot see are left out of the breadcrumb chain."""
        visible_group = Group.objects.create(name="Visible Group")
        hidden_group = Group.objects.create(name="Hidden Group")

        grandparent = FolderFactory.create(name="Hidden Grandparent")
        grandparent.allowed_groups.add(hidden_group)
        parent = FolderFactory.create(name="Visible Parent", parent=grandparent)
        parent.allowed_groups.add(visible_group)
        child = FolderFactory.create(name="Visible Child", parent=parent)
        child.allowed_groups.add(visible_group)

        user = UserFactory.create(email="member@ugent.be")
        user.groups.add(visible_group)
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": child.uuid}))

        assert response.status_code == 200
        content = response.content.decode()
        assert "Visible Parent" in content
        assert "Visible Child" in content
        assert "Hidden Grandparent" not in content

    def test_private_folder_view_handles_parent_cycles(self, client):
        """A corrupt parent chain must not hang the breadcrumb walk."""
        folder_a = FolderFactory.create(name="Folder A", is_public=True)
        folder_b = FolderFactory.create(name="Folder B", parent=folder_a, is_public=True)
        folder_a.parent = folder_b
        folder_a.save(update_fields=["parent"])

        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_folder", kwargs={"uuid": folder_a.uuid}))

        assert response.status_code == 200
        assert b"Folder A" in response.content

    def test_private_events_lists_all_events_with_date_prefix(self, client):
        older_event = EventFactory.create(title="Older Event", start_date=date(2026, 1, 5), end_date=date(2026, 1, 6))
        newer_event = EventFactory.create(title="Newer Event", start_date=date(2026, 2, 3), end_date=date(2026, 2, 4))

        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_events"))

        body = response.content.decode()
        assert response.status_code == 200
        assert "260105 Older Event" in body
        assert "260203 Newer Event" in body
        assert body.index(newer_event.title) < body.index(older_event.title)

    def test_private_event_files_shows_accessible_files_grouped_by_session(self, client):
        event = EventFactory.create(title="Kick-off")
        session_a = SessionFactory.create(event=event, title="Session A")
        session_b = SessionFactory.create(event=event, title="Session B")
        session_ct = ContentType.objects.get_for_model(session_a)

        File.objects.create(
            content_type=session_ct,
            object_id=session_a.pk,
            file="1/1/public-a.pdf",
            label="Public A",
            is_public=True,
        )
        File.objects.create(
            content_type=session_ct,
            object_id=session_b.pk,
            file="1/1/public-b.pdf",
            label="Public B",
            is_public=True,
        )

        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_event_files", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Session A" in response.content
        assert b"Session B" in response.content
        assert b"Public A" in response.content
        assert b"Public B" in response.content
        assert "no-cache" in response["Cache-Control"]

    def test_private_event_files_omits_sessions_without_accessible_files(self, client):
        event = EventFactory.create(title="Kick-off")
        session_with_file = SessionFactory.create(event=event, title="Session With File")
        SessionFactory.create(event=event, title="Session Without File")
        File.objects.create(
            content_type=ContentType.objects.get_for_model(session_with_file),
            object_id=session_with_file.pk,
            file="1/1/public.pdf",
            label="Public File",
            is_public=True,
        )

        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_event_files", kwargs={"uuid": event.uuid}))

        assert b"Session With File" in response.content
        assert b"Session Without File" not in response.content

    def test_private_event_files_empty_message(self, client):
        event = EventFactory.create(title="Kick-off")
        SessionFactory.create(event=event, title="Session")

        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("private_event_files", kwargs={"uuid": event.uuid}))

        assert b"No event files are available for your account yet." in response.content

    def test_footer_shows_private_area_and_sign_out_for_non_staff_user(self, client):
        user = UserFactory.create(email="member@ugent.be")
        client.force_login(user)

        response = client.get(reverse("homepage"))

        assert b"Private area" in response.content
        assert b"Sign out" in response.content
        assert b"Admin area" not in response.content

    def test_footer_shows_admin_area_for_staff_user(self, client):
        user = UserFactory.create(email="staff@ugent.be", is_staff=True)
        client.force_login(user)

        response = client.get(reverse("homepage"))

        assert b"Admin area" in response.content

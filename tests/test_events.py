"""Tests for Event and Place models."""

import time
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.contrib import admin
from django.contrib.contenttypes.models import ContentType
from django.core import mail, signing
from django.core.exceptions import ValidationError
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from reveng_ai.models import Event, FeeConfig, File, Registration, Session
from reveng_ai.models.event_registrations import (
    EVENT_REGISTRATION_ACCESS_SALT,
    REGISTRATION_FILE_ACCESS_SALT,
    DietaryRequirements,
)
from reveng_ai.site.admin.events import EventAdmin
from reveng_ai.site.forms import RegistrationForm
from reveng_ai.site.schemas.events import EventSchema
from tests import EventFactory, PlaceFactory, RegistrationFactory, SessionFactory, UserFactory


@pytest.mark.django_db
class TestPlaceModel:
    """Tests for the Place model."""

    def test_place_creation(self):
        place = PlaceFactory.create(name="Technicum", city="Ghent", country="BE")
        assert place.name == "Technicum"
        assert place.city == "Ghent"
        assert place.country == "BE"
        assert place.uuid is not None

    def test_place_str_with_city(self):
        place = PlaceFactory.create(name="Technicum", city="Ghent")
        assert str(place) == "Technicum (Ghent)"

    def test_place_str_without_city(self):
        place = PlaceFactory.create(name="Online Venue", city="")
        assert str(place) == "Online Venue"

    def test_place_schema_org(self):
        place = PlaceFactory.create(
            name="Technicum",
            address="Sint-Pietersnieuwstraat 41",
            postal_code="9000",
            city="Ghent",
            country="BE",
        )
        schema = place.to_schema_org()
        assert schema["@type"] == "Place"
        assert schema["name"] == "Technicum"
        assert schema["address"]["@type"] == "PostalAddress"
        assert schema["address"]["addressLocality"] == "Ghent"
        assert schema["address"]["addressCountry"] == "BE"

    def test_place_schema_org_custom_type(self):
        place = PlaceFactory.create(schema_org_type="EventVenue")
        schema = place.to_schema_org()
        assert schema["@type"] == "EventVenue"


@pytest.mark.django_db
class TestEventModel:
    """Tests for the Event model."""

    def test_event_creation(self):
        event = EventFactory.create(title="RevEngAI Kick-off")
        assert event.title == "RevEngAI Kick-off"
        assert event.type == Event.Type.KICKOFF
        assert event.uuid is not None

    def test_event_str(self):
        event = EventFactory.create(title="Demo Day")
        assert str(event) == "Demo Day"

    def test_event_is_past(self):
        today = timezone.localdate()
        past = EventFactory.create(
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=5),
        )
        future = EventFactory.create(
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=10),
        )
        assert past.is_past is True
        assert future.is_past is False

    def test_event_rejects_end_date_before_start_date(self):
        event = EventFactory.build(start_date=date(2026, 5, 2), end_date=date(2026, 5, 1))

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "end_date" in exc_info.value.message_dict

    def test_event_is_past_uses_local_date(self):
        # 2026-06-01 22:30 UTC is 2026-06-02 00:30 in Brussels.
        instant = datetime(2026, 6, 1, 22, 30, tzinfo=UTC)
        ends_yesterday = EventFactory.create(start_date=date(2026, 6, 1), end_date=date(2026, 6, 1))
        ends_today = EventFactory.create(start_date=date(2026, 5, 31), end_date=date(2026, 6, 2))

        with patch("django.utils.timezone.now", return_value=instant):
            assert ends_yesterday.is_past is True
            assert ends_today.is_past is False

    def test_event_is_multiday(self):
        today = timezone.now().date()
        single = EventFactory.create(
            start_date=today,
            end_date=today,
        )
        multi = EventFactory.create(
            start_date=today,
            end_date=today + timedelta(days=2),
        )
        assert single.is_multiday is False
        assert multi.is_multiday is True

    def test_event_is_free_by_default(self):
        event = EventFactory.create()
        assert event.is_free is True

    def test_event_with_fees(self):
        event = EventFactory.create(
            fee_config={"regular": 50, "student": 25, "currency": "EUR"},
        )
        assert event.is_free is False
        assert event.fees.regular == 50
        assert event.fees.student == 25

    def test_event_fees_defaults(self):
        event = EventFactory.create(fee_config={})
        fees = event.fees
        assert fees.regular == 0
        assert fees.student == 0
        assert fees.currency == "EUR"

    def test_event_not_free_when_only_student_fee_is_set(self):
        event = EventFactory.create(fee_config={"student": 25, "currency": "EUR"})

        assert event.is_free is False

    def test_event_uses_early_bird_fees_before_deadline(self):
        event = EventFactory.create(
            fee_config={
                "regular": 100,
                "student": 50,
                "currency": "EUR",
                "early_deadline": (timezone.localdate() + timedelta(days=7)).isoformat(),
                "early_regular": 80,
                "early_student": 40,
            }
        )

        assert event.early_bird_prices_apply is True
        assert event.current_regular_fee == 80
        assert event.current_student_fee == 40

    def test_event_uses_regular_fees_after_early_deadline(self):
        event = EventFactory.create(
            fee_config={
                "regular": 100,
                "student": 50,
                "currency": "EUR",
                "early_deadline": (timezone.localdate() - timedelta(days=1)).isoformat(),
                "early_regular": 80,
                "early_student": 40,
            }
        )

        assert event.early_bird_prices_apply is False
        assert event.current_regular_fee == 100
        assert event.current_student_fee == 50

    def test_event_location_display_with_place(self):
        place = PlaceFactory.create(name="Technicum", city="Ghent")
        event = EventFactory.create(place=place)
        assert event.location_display == "Technicum (Ghent)"

    def test_event_location_display_external_location(self):
        event = EventFactory.create(external_location="EPFL, Lausanne")
        assert event.location_display == "EPFL, Lausanne"

    def test_event_location_display_online(self):
        event = EventFactory.create()
        assert event.location_display == "Online"

    def test_event_ordering(self):
        today = timezone.now().date()
        older = EventFactory.create(
            title="Older",
            start_date=today - timedelta(days=30),
            end_date=today - timedelta(days=25),
        )
        newer = EventFactory.create(
            title="Newer",
            start_date=today,
            end_date=today + timedelta(days=1),
        )
        events = list(Event.objects.all())
        assert events[0] == newer
        assert events[1] == older

    def test_event_schema_org_basic(self):
        event = EventFactory.create(
            title="Kick-off",
            summary="A short summary.",
            description="Our first event with a longer description.",
            start_date=date(2026, 3, 15),
            end_date=date(2026, 3, 15),
        )
        schema = event.to_schema_org()
        assert schema["@type"] == "Event"
        assert schema["name"] == "Kick-off"
        assert schema["startDate"] == "2026-03-15"
        assert schema["description"] == "A short summary."
        assert "offers" not in schema

    def test_event_schema_org_falls_back_to_description(self):
        description = "x" * 250
        event = EventFactory.create(
            summary="",
            description=description,
        )
        schema = event.to_schema_org()
        assert schema["description"] == description[:200]
        assert len(schema["description"]) == 200

    def test_event_schema_org_with_place(self):
        place = PlaceFactory.create(name="Technicum", city="Ghent", country="BE")
        event = EventFactory.create(place=place)
        schema = event.to_schema_org()
        assert "location" in schema
        assert schema["location"]["name"] == "Technicum"

    def test_event_schema_org_with_fees(self):
        event = EventFactory.create(fee_config={"regular": 100, "currency": "EUR"})
        schema = event.to_schema_org()
        assert schema["offers"]["@type"] == "Offer"
        assert schema["offers"]["price"] == 100

    def test_event_schema_org_uses_early_bird_price(self):
        event = EventFactory.create(
            fee_config={
                "regular": 100,
                "currency": "EUR",
                "early_deadline": (timezone.localdate() + timedelta(days=7)).isoformat(),
                "early_regular": 80,
            }
        )
        schema = event.to_schema_org()

        assert schema["offers"]["price"] == 80

    def test_event_schema_org_uses_student_fee_when_regular_is_zero(self):
        event = EventFactory.create(fee_config={"student": 25, "currency": "EUR"})
        schema = event.to_schema_org()

        assert schema["offers"]["price"] == 25

    def test_event_schema_org_workshop_type(self):
        event = EventFactory.create(type=Event.Type.WORKSHOP)
        schema = event.to_schema_org()
        assert schema["@type"] == "EducationEvent"


@pytest.mark.django_db
class TestRegistrationDeadline:
    """Tests for the is_registration_open property and its deadline enforcement."""

    def test_open_event_without_deadline(self):
        event = EventFactory.create(is_open=True, registration_deadline=None)
        assert event.is_registration_open is True

    def test_closed_event_without_deadline(self):
        event = EventFactory.create(is_open=False, registration_deadline=None)
        assert event.is_registration_open is False

    def test_open_event_with_future_deadline(self):
        event = EventFactory.create(
            is_open=True,
            registration_deadline=timezone.now() + timedelta(hours=24),
        )
        assert event.is_registration_open is True

    def test_open_event_past_deadline_is_closed(self):
        event = EventFactory.create(
            is_open=True,
            registration_deadline=timezone.now() - timedelta(hours=1),
        )
        assert event.is_registration_open is False

    def test_closed_event_with_future_deadline_is_still_closed(self):
        event = EventFactory.create(
            is_open=False,
            registration_deadline=timezone.now() + timedelta(hours=24),
        )
        assert event.is_registration_open is False

    def test_past_event_is_closed_even_if_is_open_flag_is_true(self):
        # Regression: is_open was never toggled off after the event ended.
        event = EventFactory.create(
            is_open=True,
            start_date=timezone.now().date() - timedelta(days=2),
            end_date=timezone.now().date() - timedelta(days=1),
            registration_deadline=None,
        )
        assert event.is_registration_open is False

    def test_registration_closes_on_brussels_date_boundary(self):
        # 2026-06-01 22:30 UTC is 2026-06-02 00:30 in Brussels.
        instant = datetime(2026, 6, 1, 22, 30, tzinfo=UTC)
        event = EventFactory.create(
            is_open=True,
            start_date=date(2026, 6, 1),
            end_date=date(2026, 6, 1),
            registration_deadline=None,
        )

        with patch("django.utils.timezone.now", return_value=instant):
            response = Client().get(reverse("registration_create", kwargs={"uuid": event.uuid}))

        assert response.status_code == 410


@pytest.mark.django_db
class TestExternalEvents:
    """Tests for external event logic (orthogonal to event type)."""

    def test_event_without_url_is_not_external(self):
        event = EventFactory.create(external_url="")
        assert event.is_external is False

    def test_event_with_url_is_external(self):
        event = EventFactory.create(external_url="https://example.com/conf")
        assert event.is_external is True

    @pytest.mark.parametrize("event_type", list(Event.Type))
    def test_any_type_can_be_external(self, event_type: str):
        event = EventFactory.create(type=event_type, external_url="https://ext.example.com")
        assert event.is_external is True

    def test_external_workshop(self):
        event = EventFactory.create(
            type=Event.Type.WORKSHOP,
            external_url="https://conf.example.com/workshop",
            external_location="MIT, Cambridge",
        )
        assert event.is_external is True
        assert event.type == Event.Type.WORKSHOP
        assert event.location_display == "MIT, Cambridge"

    def test_external_event_cannot_open_registration(self):
        event = EventFactory.create(
            external_url="https://example.com/conf",
            is_open=True,
        )
        with pytest.raises(ValidationError) as exc_info:
            event.clean()
        assert "is_open" in exc_info.value.message_dict


@pytest.mark.django_db
class TestCapacityAndWaitlist:
    """Tests for max_participants, waiting list, and spot promotion."""

    def test_unlimited_event_is_not_full(self):
        event = EventFactory.create(max_participants=0)
        assert event.has_participant_limit is False
        assert event.is_full is False
        assert event.available_spots is None

    def test_available_spots_decreases(self):
        event = EventFactory.create(max_participants=2)
        RegistrationFactory.create(event=event, is_confirmed=True)
        assert event.available_spots == 1

    def test_event_becomes_full(self):
        event = EventFactory.create(max_participants=2)
        RegistrationFactory.create(event=event, is_confirmed=True)
        RegistrationFactory.create(event=event, is_confirmed=True)
        assert event.is_full is True
        assert event.available_spots == 0

    def test_unconfirmed_registrations_hold_spots(self):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=False)
        assert event.is_full is True
        assert event.available_spots == 0

    def test_auto_waitlist_when_full(self):
        event = EventFactory.create(max_participants=1)
        first = RegistrationFactory.create(event=event, is_confirmed=True)
        second = RegistrationFactory.create(event=event, is_confirmed=True)

        assert first.has_spot is True
        assert second.has_spot is False
        assert second.is_waitlisted is True

    def test_waitlist_uses_locked_event_not_stale_instance(self):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        event.max_participants = 10  # stale in-memory value; DB is still full

        late = Registration(event=event, name="Late", email="late@example.com", affiliation="Example")
        late.save()

        assert late.has_spot is False

    def test_no_waitlist_when_unlimited(self):
        event = EventFactory.create(max_participants=0)
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        assert reg.has_spot is True

    def test_no_waitlist_without_event(self):
        reg = RegistrationFactory.create(event=None)
        assert reg.has_spot is True

    def test_promote_on_delete(self, email_templates, django_capture_on_commit_callbacks):
        event = EventFactory.create(max_participants=1)
        first = RegistrationFactory.create(event=event, is_confirmed=True)
        second = RegistrationFactory.create(event=event, is_confirmed=True)

        assert second.has_spot is False

        with django_capture_on_commit_callbacks(execute=True):
            first.delete()

        second.refresh_from_db()
        assert second.has_spot is True
        assert second.email in mail.outbox[-1].to

    def test_promote_respects_order(self):
        event = EventFactory.create(max_participants=1)
        first = RegistrationFactory.create(event=event, is_confirmed=True)
        second = RegistrationFactory.create(event=event, is_confirmed=True)
        third = RegistrationFactory.create(event=event, is_confirmed=True)

        first.delete()
        second.refresh_from_db()
        third.refresh_from_db()
        assert second.has_spot is True
        assert third.has_spot is False

    def test_no_promotion_when_still_full(self):
        event = EventFactory.create(max_participants=2)
        RegistrationFactory.create(event=event, is_confirmed=True)
        RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)

        assert waitlisted.has_spot is False
        result = event.promote_from_waitlist()
        assert result is None

    def test_promotion_uses_locked_event_not_stale_instance(self):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)
        event.max_participants = 10  # stale; DB is still full

        assert event.promote_from_waitlist() is None

        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is False

    def test_no_promotion_when_no_waitlist(self):
        event = EventFactory.create(max_participants=5)
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        reg.delete()
        result = event.promote_from_waitlist()
        assert result is None

    def test_delete_waitlisted_no_promotion(self):
        event = EventFactory.create(max_participants=1)
        first = RegistrationFactory.create(event=event, is_confirmed=True)
        second = RegistrationFactory.create(event=event, is_confirmed=True)

        second.delete()
        first.refresh_from_db()
        assert first.has_spot is True


@pytest.mark.django_db
class TestRegistrationWithEvent:
    """Tests for Registration linked to an Event."""

    def test_registration_with_event(self):
        event = EventFactory.create(title="Kick-off")
        registration = RegistrationFactory.create(event=event)
        assert registration.event == event
        assert registration in event.registrations.all()

    def test_registration_without_event(self):
        registration = RegistrationFactory.create(event=None)
        assert registration.event is None

    def test_registration_dietary_defaults(self):
        registration = RegistrationFactory.create()
        dietary = registration.dietary_requirements
        assert dietary.diet == "normal"
        assert dietary.other == ""

    def test_registration_dietary_full(self):
        registration = RegistrationFactory.create(
            dietary={"diet": "vegetarian", "other": "nut allergy"},
        )
        dietary = registration.dietary_requirements
        assert dietary.diet == "vegetarian"
        assert dietary.other == "nut allergy"


class TestFeeConfigPydantic:
    """Tests for the FeeConfig pydantic model."""

    def test_defaults(self):
        config = FeeConfig()
        assert config.regular == 0
        assert config.student == 0
        assert config.currency == "EUR"
        assert config.early_deadline is None

    def test_with_early_bird(self):
        config = FeeConfig(
            regular=100,
            student=50,
            early_deadline=datetime(2026, 3, 1).date(),
            early_regular=80,
            early_student=40,
        )
        assert config.early_regular == 80
        assert config.early_deadline == date(2026, 3, 1)

    def test_serialization_roundtrip(self):
        config = FeeConfig(regular=100, student=50)
        data = config.model_dump()
        restored = FeeConfig.model_validate(data)
        assert restored.regular == 100


class TestDietaryRequirementsPydantic:
    """Tests for the DietaryRequirements pydantic model."""

    def test_defaults(self):
        dietary = DietaryRequirements()
        assert dietary.diet == "normal"
        assert dietary.other == ""

    def test_custom_values(self):
        dietary = DietaryRequirements(diet="vegan", other="nut allergy")
        assert dietary.diet == "vegan"
        assert dietary.other == "nut allergy"


@pytest.mark.django_db
class TestSessionModel:
    """Tests for the Session model."""

    def test_session_creation(self):
        session = SessionFactory.create(title="Morning Meeting")
        assert session.title == "Morning Meeting"
        assert session.event is not None
        assert session.uuid is not None

    def test_session_rejects_end_before_start(self):
        session = SessionFactory.build(
            event=EventFactory.create(),
            start_at=datetime(2026, 1, 15, 10, 0, tzinfo=UTC),
            end_at=datetime(2026, 1, 15, 9, 0, tzinfo=UTC),
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "end_at" in exc_info.value.message_dict

    def test_session_rejects_dates_outside_event(self):
        event = EventFactory.create(start_date=date(2026, 5, 1), end_date=date(2026, 5, 2))
        session = SessionFactory.build(
            event=event,
            start_at=datetime(2026, 5, 3, 9, 0, tzinfo=UTC),
            end_at=datetime(2026, 5, 3, 11, 0, tzinfo=UTC),
        )

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "start_at" in exc_info.value.message_dict

    def test_session_validation_uses_edited_parent_dates(self):
        event = EventFactory.create(start_date=date(2026, 5, 1), end_date=date(2026, 5, 5))
        session = SessionFactory.create(
            event=event,
            start_at=datetime(2026, 5, 4, 9, 0, tzinfo=UTC),
            end_at=datetime(2026, 5, 4, 11, 0, tzinfo=UTC),
        )
        event.end_date = date(2026, 5, 3)
        session.event = event

        with pytest.raises(ValidationError) as exc_info:
            session.full_clean()

        assert "start_at" in exc_info.value.message_dict

    def test_session_str(self):
        session = SessionFactory.create(title="Advisory Board")
        assert str(session) == "Advisory Board"

    @pytest.mark.parametrize(
        ("start_at", "expected"),
        [
            (datetime(2026, 1, 15, 8, 0, tzinfo=UTC), "09:00 - Coffee"),
            (datetime(2026, 7, 15, 8, 0, tzinfo=UTC), "10:00 - Coffee"),
        ],
    )
    def test_inline_title_uses_brussels_time(self, start_at, expected):
        session = SessionFactory.create(title="Coffee", start_at=start_at, end_at=start_at + timedelta(hours=1))

        assert session.get_inline_title() == expected

    @pytest.mark.parametrize(
        ("start_at", "expected"),
        [
            (datetime(2026, 1, 15, 8, 0, tzinfo=UTC), "Morning (09:00–11:00)"),
            (datetime(2026, 7, 15, 8, 0, tzinfo=UTC), "Morning (10:00–12:00)"),
        ],
    )
    def test_session_label_uses_brussels_time(self, start_at, expected):
        session = SessionFactory.create(title="Morning", start_at=start_at, end_at=start_at + timedelta(hours=2))

        assert RegistrationForm._session_label(session) == expected

    def test_session_ordering(self):
        event = EventFactory.create()
        early = SessionFactory.create(
            event=event,
            title="Morning",
            start_at=timezone.now(),
            end_at=timezone.now() + timedelta(hours=2),
        )
        late = SessionFactory.create(
            event=event,
            title="Afternoon",
            start_at=timezone.now() + timedelta(hours=4),
            end_at=timezone.now() + timedelta(hours=6),
        )
        sessions = list(event.sessions.all())
        assert sessions[0] == early
        assert sessions[1] == late

    def test_optional_session(self):
        session = SessionFactory.create(visibility=Session.Visibility.OPTIONAL)
        assert session.is_optional is True
        assert session.visibility == Session.Visibility.OPTIONAL

    def test_required_session(self):
        session = SessionFactory.create(visibility=Session.Visibility.REQUIRED)
        assert session.is_required is True
        assert session.is_optional is False

    def test_private_session(self):
        session = SessionFactory.create(visibility=Session.Visibility.PRIVATE)
        assert session.is_private is True
        assert session.is_optional is False
        assert len(session.invite_code) == 8

    def test_invite_code_auto_generated(self):
        s1 = SessionFactory.create()
        s2 = SessionFactory.create()
        assert len(s1.invite_code) == 8
        assert len(s2.invite_code) == 8
        assert s1.invite_code != s2.invite_code

    def test_session_schema_org(self):
        session = SessionFactory.create(title="Public Session")
        schema = session.to_schema_org()
        assert schema["@type"] == "Event"
        assert schema["name"] == "Public Session"
        assert "startDate" in schema
        assert "endDate" in schema

    def test_event_schema_org_has_part(self):
        event = EventFactory.create(
            start_date=date(2026, 4, 2),
            end_date=date(2026, 4, 2),
        )
        required = SessionFactory.create(event=event, title="Morning Session")
        optional = SessionFactory.create(event=event, title="Afternoon Session", visibility=Session.Visibility.OPTIONAL)
        SessionFactory.create(event=event, title="Private Session", visibility=Session.Visibility.PRIVATE)
        schema = event.to_schema_org()

        assert "hasPart" in schema
        assert [part["name"] for part in schema["hasPart"]] == [required.title, optional.title]

    def test_registration_sessions_m2m(self):
        event = EventFactory.create()
        optional = SessionFactory.create(event=event, visibility=Session.Visibility.OPTIONAL, title="Optional")
        registration = RegistrationFactory.create(event=event)
        registration.sessions.add(optional)
        assert optional in registration.sessions.all()
        assert registration in optional.registrations.all()

    def test_has_participant_is_cached_per_session(self, django_assert_num_queries):
        session = SessionFactory.create()
        user = UserFactory.create(email="participant@example.com")
        registration = RegistrationFactory.create(
            event=session.event, email=user.email, is_confirmed=True, has_spot=True
        )
        registration.sessions.add(session)

        with django_assert_num_queries(2):
            assert session.has_participant(user) is True

        with django_assert_num_queries(0):
            assert session.has_participant(user) is True

    def test_has_participant_requires_confirmation_and_spot(self):
        user = UserFactory.create(email="participant@example.com")

        unconfirmed_event = EventFactory.create()
        unconfirmed_session = SessionFactory.create(event=unconfirmed_event)
        unconfirmed = RegistrationFactory.create(
            event=unconfirmed_event, email=user.email, is_confirmed=False, has_spot=True
        )
        unconfirmed.sessions.add(unconfirmed_session)

        waitlisted_event = EventFactory.create()
        waitlisted_session = SessionFactory.create(event=waitlisted_event)
        waitlisted = RegistrationFactory.create(
            event=waitlisted_event, email=user.email, is_confirmed=True, has_spot=False
        )
        waitlisted.sessions.add(waitlisted_session)

        assert unconfirmed_session.has_participant(user) is False
        assert waitlisted_session.has_participant(user) is False

    def test_has_participant_is_case_insensitive(self):
        session = SessionFactory.create()
        user = UserFactory.create(email="Participant@Example.com")
        registration = RegistrationFactory.create(
            event=session.event, email="participant@example.com", is_confirmed=True, has_spot=True
        )
        registration.sessions.add(session)

        assert session.has_participant(user) is True

    def test_has_participant_requires_the_session(self):
        session = SessionFactory.create()
        other_session = SessionFactory.create(event=session.event)
        user = UserFactory.create(email="participant@example.com")
        registration = RegistrationFactory.create(
            event=session.event, email=user.email, is_confirmed=True, has_spot=True
        )
        registration.sessions.add(other_session)

        assert session.has_participant(user) is False

    def test_has_participant_without_email(self):
        session = SessionFactory.create()
        user = UserFactory.create(email="")

        assert session.has_participant(user) is False

    def test_has_participant_cache_cleared_on_refresh(self):
        session = SessionFactory.create()
        user = UserFactory.create(email="participant@example.com")
        assert session.has_participant(user) is False

        registration = RegistrationFactory.create(
            event=session.event, email=user.email, is_confirmed=True, has_spot=True
        )
        registration.sessions.add(session)
        session.refresh_from_db()

        assert session.has_participant(user) is True


@pytest.mark.django_db
class TestEventViews:
    """Tests for event list and detail views."""

    def test_event_list_page(self):
        EventFactory.create(title="Upcoming Event")
        client = Client()
        response = client.get(reverse("event_list"))
        assert response.status_code == 200
        assert b"Upcoming Event" in response.content

    def test_event_list_separates_past_and_upcoming(self):
        today = timezone.localdate()
        past_older = EventFactory.create(
            title="Past Older",
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=9),
        )
        past_yesterday = EventFactory.create(
            title="Past Yesterday",
            start_date=today - timedelta(days=2),
            end_date=today - timedelta(days=1),
        )
        upcoming_today = EventFactory.create(title="Upcoming Today", start_date=today, end_date=today)
        upcoming_later = EventFactory.create(
            title="Upcoming Later",
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=6),
        )

        response = Client().get(reverse("event_list"))

        assert list(response.context["upcoming_events"]) == [upcoming_today, upcoming_later]
        assert list(response.context["past_events"]) == [past_yesterday, past_older]

        visible = response.content.decode().split("</script>", 1)[-1]
        assert (
            visible.index("Upcoming Events")
            < visible.index("Upcoming Today")
            < visible.index("Upcoming Later")
            < visible.index("Past Events")
            < visible.index("Past Yesterday")
            < visible.index("Past Older")
        )

    def test_event_list_shows_empty_upcoming_message(self):
        today = timezone.localdate()
        EventFactory.create(
            title="Past Event",
            start_date=today - timedelta(days=2),
            end_date=today - timedelta(days=1),
        )

        response = Client().get(reverse("event_list"))

        assert b"No upcoming events at the moment." in response.content

    def test_event_detail_page(self):
        place = PlaceFactory.create(
            name="Technicum",
            address="Sint-Pietersnieuwstraat 41",
            postal_code="9000",
            city="Ghent",
            country="BE",
            description="Venue **notes**",
        )
        event = EventFactory.create(title="Kick-off", place=place)
        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}))
        assert response.status_code == 200
        assert b"Kick-off" in response.content
        assert f"<title>{event.title} — RevEngAI</title>".encode() in response.content
        assert "no-cache" in response["Cache-Control"]
        assert b"Technicum" in response.content
        assert b"Sint-Pietersnieuwstraat 41" in response.content
        assert b"9000 Ghent" in response.content
        assert b"BE" in response.content
        assert b"<strong>notes</strong>" in response.content

    def test_event_detail_escapes_title(self):
        event = EventFactory.create(title="<script>alert(1)</script>")
        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        assert b"<script>alert(1)</script>" not in response.content
        assert "<title>&lt;script&gt;alert(1)&lt;/script&gt; — RevEngAI</title>".encode() in response.content

    def test_event_detail_has_json_ld(self):
        event = EventFactory.create(title="Demo Day")
        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}))
        assert b"application/ld+json" in response.content
        assert b"Demo Day" in response.content

    def test_event_detail_schema_uses_workshop_type(self):
        event = EventFactory.create(type=Event.Type.WORKSHOP)

        graph = EventSchema(RequestFactory().get("/"), event).to_graph()

        assert graph["@graph"][0]["@type"] == "EducationEvent"
        assert EventSchema(RequestFactory().get("/"), event).to_stub()["@type"] == "Event"

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))
        assert b'"@type": "EducationEvent"' in response.content

    def test_event_detail_shows_remaining_spots_and_fees(self):
        event = EventFactory.create(
            is_open=True,
            max_participants=30,
            fee_config={"regular": 50, "student": 25, "currency": "EUR"},
        )
        for _ in range(28):
            RegistrationFactory.create(event=event, is_confirmed=True)

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        body = response.content.decode()
        assert "2 spots remaining." in body
        assert "Registration fee: 50 EUR" in body
        assert "(25 EUR for students)" in body
        assert "Register" in body

    def test_event_detail_shows_early_bird_fees(self):
        early_deadline = timezone.localdate() + timedelta(days=7)
        event = EventFactory.create(
            is_open=True,
            fee_config={
                "regular": 100,
                "student": 50,
                "currency": "EUR",
                "early_deadline": early_deadline.isoformat(),
                "early_regular": 80,
                "early_student": 40,
            },
        )

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        body = response.content.decode()
        assert "80 EUR" in body
        assert "(40 EUR for students)" in body
        assert "Early-bird" in body
        assert date_format(early_deadline, "N j, Y") in body

    def test_event_detail_shows_waiting_list_notice_when_full(self):
        event = EventFactory.create(is_open=True, max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        body = response.content.decode()
        assert "This event is currently full. You can still register to be placed on the waiting list." in body
        assert "Register" in body

    def test_event_detail_shows_closed_message(self):
        event = EventFactory.create(is_open=False)

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        body = response.content.decode()
        assert "Registration for this event is closed." in body
        assert "Register</a>" not in body

    def test_external_event_detail_shows_link_and_no_registration(self):
        event = EventFactory.create(
            is_open=False,
            external_url="https://example.com/conf",
            external_location="EPFL, Lausanne",
        )

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        body = response.content.decode()
        assert 'href="https://example.com/conf"' in body
        assert "Visit event page" in body
        assert "EPFL, Lausanne" in body
        assert "Registration" not in body

    def test_event_detail_404_for_invalid_uuid(self):
        import uuid as uuid_mod

        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": uuid_mod.uuid4()}))
        assert response.status_code == 404

    def test_event_list_in_nav(self):
        client = Client()
        response = client.get(reverse("homepage"))
        assert b"/events/" in response.content

    def test_event_detail_shows_sessions(self):
        event = EventFactory.create()
        SessionFactory.create(event=event, title="Morning Block", visibility=Session.Visibility.OPTIONAL)
        private = SessionFactory.create(event=event, title="Closed Block", visibility=Session.Visibility.PRIVATE)

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        body = response.content.decode()
        assert "Morning Block" in body
        assert "(optional)" in body
        assert "Closed Block" in body
        assert "(invitation only)" in body
        assert private.invite_code not in body

    def test_homepage_shows_upcoming_event(self):
        today = timezone.localdate()
        next_event = EventFactory.create(
            title="Next Big Thing",
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=3),
        )
        EventFactory.create(
            title="Later Event",
            start_date=today + timedelta(days=10),
            end_date=today + timedelta(days=11),
        )

        response = Client().get(reverse("homepage"))

        body = response.content.decode()
        assert next_event.title in body
        assert "Later Event" not in body
        assert "Learn more" in body

    def test_homepage_shows_no_event_card_when_nothing_is_upcoming(self):
        response = Client().get(reverse("homepage"))

        assert b"Upcoming Event" not in response.content

    def test_homepage_hides_event_that_ended_locally_yesterday(self):
        # 2026-06-01 22:30 UTC is 2026-06-02 00:30 in Brussels.
        instant = datetime(2026, 6, 1, 22, 30, tzinfo=UTC)
        EventFactory.create(title="Ends Yesterday", start_date=date(2026, 6, 1), end_date=date(2026, 6, 1))

        with patch("django.utils.timezone.now", return_value=instant):
            response = Client().get(reverse("homepage"))

        assert b"Ends Yesterday" not in response.content

    def test_event_detail_shows_public_session_files_to_anonymous(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        session_ct = ContentType.objects.get_for_model(session)
        File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/public-agenda.pdf",
            label="Public Agenda",
            is_public=True,
        )

        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Public Agenda" in response.content
        assert b">Public</span>" in response.content

    def test_event_detail_hides_private_session_files_without_registration_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        session_ct = ContentType.objects.get_for_model(session)
        File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )

        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Private Briefing" not in response.content

    def test_event_detail_hides_private_session_files_for_waitlisted_registration_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )
        registration = RegistrationFactory.create(
            event=event, email="waitlisted@example.com", is_confirmed=True, has_spot=False
        )
        registration.sessions.add(session)
        access_token = signing.dumps(str(registration.uuid), salt=EVENT_REGISTRATION_ACCESS_SALT)

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}), {"rt": access_token})

        assert response.status_code == 200
        assert b"Private Briefing" not in response.content

    def test_event_detail_ignores_invalid_registration_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}), {"rt": "bad-token"})

        assert response.status_code == 200
        assert b"Private Briefing" not in response.content

    def test_event_detail_ignores_expired_registration_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)
        access_token = signing.dumps(str(registration.uuid), salt=EVENT_REGISTRATION_ACCESS_SALT)

        with patch("django.core.signing.time.time", return_value=time.time() + 7 * 24 * 3600 + 1):
            response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}), {"rt": access_token})

        assert response.status_code == 200
        assert b"Private Briefing" not in response.content

    def test_event_detail_shows_private_session_files_with_registration_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        session_ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, email="participant@example.com", is_confirmed=True)
        registration.sessions.add(session)
        access_token = signing.dumps(str(registration.uuid), salt=EVENT_REGISTRATION_ACCESS_SALT)

        client = Client()
        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}), {"rt": access_token})

        assert response.status_code == 200
        assert b"Private Briefing" in response.content
        assert reverse("registration_media_file", kwargs={"uuid": file_obj.uuid}).encode() in response.content

    def test_event_detail_ignores_registration_token_for_other_event(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Morning Block")
        session_ct = ContentType.objects.get_for_model(session)
        File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )
        other_event = EventFactory.create()
        registration = RegistrationFactory.create(event=other_event, is_confirmed=True)
        registration.sessions.add(session)
        access_token = signing.dumps(str(registration.uuid), salt=EVENT_REGISTRATION_ACCESS_SALT)

        response = Client().get(reverse("event_detail", kwargs={"uuid": event.uuid}), {"rt": access_token})

        assert response.status_code == 200
        assert b"Private Briefing" not in response.content

    def test_registration_media_file_allows_valid_registration_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        session_ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, email="participant@example.com", is_confirmed=True)
        registration.sessions.add(session)
        access_token = signing.dumps(
            {"file": str(file_obj.uuid), "registration": str(registration.uuid)},
            salt=REGISTRATION_FILE_ACCESS_SALT,
        )

        mock_s3 = SimpleNamespace(
            raw=iter([b"content"]), headers={"Content-Type": "application/pdf", "Content-Length": "7"}
        )
        with patch("reveng_ai.site.views.files.get_s3_response", return_value=mock_s3):
            client = Client()
            response = client.get(
                reverse("registration_media_file", kwargs={"uuid": file_obj.uuid}), {"t": access_token}
            )

        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"content"

    def test_registration_media_file_unknown_returns_404(self):
        response = Client().get(
            reverse("registration_media_file", kwargs={"uuid": "00000000-0000-0000-0000-000000000000"})
        )

        assert response.status_code == 404

    def test_registration_media_file_rejects_expired_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)
        access_token = signing.dumps(
            {"file": str(file_obj.uuid), "registration": str(registration.uuid)},
            salt=REGISTRATION_FILE_ACCESS_SALT,
        )

        with (
            patch("django.core.signing.time.time", return_value=time.time() + 7 * 24 * 3600 + 1),
            patch("reveng_ai.site.views.files.get_s3_response") as s3_fetch,
        ):
            response = Client().get(
                reverse("registration_media_file", kwargs={"uuid": file_obj.uuid}), {"t": access_token}
            )

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_registration_media_file_rejects_waitlisted_registration(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=False)
        registration.sessions.add(session)
        access_token = signing.dumps(
            {"file": str(file_obj.uuid), "registration": str(registration.uuid)},
            salt=REGISTRATION_FILE_ACCESS_SALT,
        )

        with patch("reveng_ai.site.views.files.get_s3_response") as s3_fetch:
            response = Client().get(
                reverse("registration_media_file", kwargs={"uuid": file_obj.uuid}), {"t": access_token}
            )

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_registration_media_file_rejects_invalid_token(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        session_ct = ContentType.objects.get_for_model(session)
        file_obj = File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )

        with patch("reveng_ai.site.views.files.get_s3_response") as s3_fetch:
            client = Client()
            response = client.get(
                reverse("registration_media_file", kwargs={"uuid": file_obj.uuid}), {"t": "bad-token"}
            )

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_registration_media_file_rejects_valid_token_for_other_file(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        session_ct = ContentType.objects.get_for_model(session)
        token_file = File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/token-file.pdf",
            is_public=False,
        )
        requested_file = File.objects.create(
            content_type=session_ct,
            object_id=session.pk,
            file="1/1/requested-file.pdf",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, email="participant@example.com", is_confirmed=True)
        registration.sessions.add(session)
        access_token = signing.dumps(
            {"file": str(token_file.uuid), "registration": str(registration.uuid)},
            salt=REGISTRATION_FILE_ACCESS_SALT,
        )

        with patch(
            "reveng_ai.site.views.files.get_s3_response", return_value=SimpleNamespace(raw=iter([b""]), headers={})
        ) as s3_fetch:
            response = Client().get(
                reverse("registration_media_file", kwargs={"uuid": requested_file.uuid}), {"t": access_token}
            )

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_registration_media_file_rejects_token_when_registration_not_in_session(self):
        event = EventFactory.create()
        allowed_session = SessionFactory.create(event=event)
        blocked_session = SessionFactory.create(event=event)
        session_ct = ContentType.objects.get_for_model(blocked_session)
        blocked_file = File.objects.create(
            content_type=session_ct,
            object_id=blocked_session.pk,
            file="1/1/private-briefing.pdf",
            label="Private Briefing",
            is_public=False,
        )
        registration = RegistrationFactory.create(event=event, email="participant@example.com", is_confirmed=True)
        registration.sessions.add(allowed_session)
        access_token = signing.dumps(
            {"file": str(blocked_file.uuid), "registration": str(registration.uuid)},
            salt=REGISTRATION_FILE_ACCESS_SALT,
        )

        with patch("reveng_ai.site.views.files.get_s3_response") as s3_fetch:
            client = Client()
            response = client.get(
                reverse("registration_media_file", kwargs={"uuid": blocked_file.uuid}),
                {"t": access_token},
            )

        s3_fetch.assert_not_called()
        assert response.status_code == 403


@pytest.mark.django_db
class TestEventAdminActions:
    """Tests for custom Event admin actions."""

    def test_notify_documents_available_action_sends_only_confirmed_with_spot(self, email_templates):
        event = EventFactory.create()
        confirmed = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        RegistrationFactory.create(event=event, is_confirmed=False, has_spot=True)
        RegistrationFactory.create(event=event, is_confirmed=True, has_spot=False)

        request = RequestFactory().post("/")
        model_admin = EventAdmin(Event, admin.site)
        model_admin.message_user = lambda *args, **kwargs: None
        queryset = Event.objects.filter(pk=event.pk)

        model_admin.notify_documents_available_action(request, queryset)

        assert len(mail.outbox) == 1
        assert confirmed.email in mail.outbox[0].to

    def test_notify_documents_available_does_not_query_per_registration(self, django_assert_num_queries):
        event = EventFactory.create()
        RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        RegistrationFactory.create(event=event, is_confirmed=False, has_spot=True)
        RegistrationFactory.create(event=event, is_confirmed=True, has_spot=False)

        request = RequestFactory().post("/")
        model_admin = EventAdmin(Event, admin.site)
        model_admin.message_user = lambda *args, **kwargs: None

        with (
            patch("reveng_ai.site.admin.events.send_documents_available_emails_task") as queue_emails,
            django_assert_num_queries(2),
        ):
            # Event query + registrations prefetch; no query per recipient.
            model_admin.notify_documents_available_action(request, Event.objects.filter(pk=event.pk))

        queued_ids = queue_emails.call_args.args[0]
        assert len(queued_ids) == 2

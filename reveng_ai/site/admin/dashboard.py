"""Custom Unfold admin dashboard: project KPIs and upcoming events."""

from collections.abc import Iterable
from typing import Any

from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from reveng_ai.models import Event, Post, Registration


UPCOMING_EVENTS_LIMIT = 8


def dashboard_callback(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    """Populate the admin index page with project KPIs and an upcoming-events table.

    :param request: The current HTTP request.
    :param context: The template context to extend.
    :returns: The extended context, including KPI counts and an events table.
    """
    today = timezone.localdate()
    upcoming_events = Event.objects.filter(end_date__gte=today).order_by("start_date")

    context.update(
        {
            "kpi_upcoming_events": upcoming_events.count(),
            "kpi_pending_registrations": Registration.objects.filter(
                is_confirmed=False, event__end_date__gte=today
            ).count(),
            "kpi_draft_posts": Post.objects.filter(is_published=False).count(),
            "upcoming_events_table": _upcoming_events_table(upcoming_events[:UPCOMING_EVENTS_LIMIT]),
        }
    )
    return context


def _upcoming_events_table(events: Iterable[Event]) -> dict[str, Any]:
    """Build the table data structure consumed by Unfold's table component.

    :param events: The upcoming events to display, ordered by start date.
    :returns: A dict with "headers" and "rows" keys.
    """
    rows = []
    for event in events:
        total = event.registrations.count()
        confirmed = event.confirmed_count
        pending = event.registrations.filter(is_confirmed=False).count()
        spots = str(event.available_spots) if event.has_participant_limit else "—"
        url = reverse("admin:reveng_ai_event_change", args=[event.pk])
        rows.append(
            [
                {"content": format_html('<a href="{}">{}</a>', url, event.title)},
                event.start_date.isoformat(),
                f"{confirmed}/{total}",
                str(pending),
                spots,
            ]
        )

    return {
        "headers": ["Event", "Start date", "Confirmed / total", "Pending", "Spots left"],
        "rows": rows,
    }

"""Background tasks for RevEngAI using Huey.

To run the Huey consumer in development:
    ./run python manage.py run_huey

In production, Huey is configured to use Redis and the worker runs
as a separate Dokku process type.
"""

from .registrations import (
    expire_unconfirmed_registrations,
    expire_unconfirmed_registrations_task,
    send_documents_available_emails_task,
    send_promotion_email_task,
)


__all__ = [
    "expire_unconfirmed_registrations",
    "expire_unconfirmed_registrations_task",
    "send_documents_available_emails_task",
    "send_promotion_email_task",
]

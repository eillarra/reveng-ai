"""Registration form for RevEng AI."""

from django import forms
from django.core import signing
from django.urls import reverse

from reveng_ai.models import Event, Registration, Session
from reveng_ai.models.event_registrations import DietaryRequirements


class RegistrationForm(forms.ModelForm):
    """Form for public event registration.

    Accepts an ``event`` keyword argument to scope session choices and
    automatically set the event FK on save.  If the event has private
    sessions, an invite code field is shown; matching private sessions
    are automatically added on save.

    Dietary requirement fields are presented as individual form fields
    and packed into the JSON ``dietary`` column via
    :class:`DietaryRequirements`.
    """

    DIET_CHOICES = [
        ("normal", "No preference"),
        ("vegetarian", "Vegetarian"),
        ("vegan", "Vegan"),
    ]

    diet = forms.ChoiceField(
        choices=DIET_CHOICES,
        required=False,
        widget=forms.RadioSelect,
        label="Diet",
    )
    dietary_other = forms.CharField(
        required=False,
        label="Other requirements",
        widget=forms.TextInput(attrs={"placeholder": "e.g. gluten-free, nut allergy"}),
    )
    sessions = forms.ModelMultipleChoiceField(
        queryset=Session.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Sessions",
    )

    class Meta:
        model = Registration
        fields = ("name", "email", "affiliation")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Full name", "autofocus": True}),
            "email": forms.EmailInput(attrs={"placeholder": "Email address"}),
            "affiliation": forms.TextInput(attrs={"placeholder": "Institution or company"}),
        }

    def __init__(self, *args, event: Event | None = None, **kwargs) -> None:
        self.event = event or getattr(kwargs.get("instance"), "event", None)
        super().__init__(*args, **kwargs)

        self.selectable_sessions: list[Session] = []
        self.required_sessions: list[Session] = []
        self.private_sessions: list[Session] = []

        if self.event:
            optional_qs = self.event.sessions.filter(visibility=Session.Visibility.OPTIONAL)
            self.selectable_sessions = list(optional_qs)
            self.required_sessions = list(self.event.sessions.filter(visibility=Session.Visibility.REQUIRED))
            self.private_sessions = list(self.event.sessions.filter(visibility=Session.Visibility.PRIVATE))

            if self.selectable_sessions:
                self.fields["sessions"].queryset = optional_qs
                self.fields["sessions"].label_from_instance = self._session_label
            else:
                del self.fields["sessions"]

            for session in self.private_sessions:
                field_name = f"invite_code_{session.pk}"
                self.fields[field_name] = forms.CharField(
                    required=False,
                    label=session.title,
                    widget=forms.TextInput(attrs={"placeholder": "Enter invite code"}),
                )

        instance = kwargs.get("instance")
        if instance and instance.pk:
            dietary = instance.dietary_requirements
            self.fields["diet"].initial = dietary.diet
            self.fields["dietary_other"].initial = dietary.other

            if "sessions" in self.fields:
                self.fields["sessions"].initial = list(
                    instance.sessions.filter(visibility=Session.Visibility.OPTIONAL).values_list("pk", flat=True)
                )

            registered_private_pks = set(
                instance.sessions.filter(visibility=Session.Visibility.PRIVATE).values_list("pk", flat=True)
            )
            for session in self.private_sessions:
                if session.pk in registered_private_pks:
                    self.fields[f"invite_code_{session.pk}"].initial = session.invite_code

    def clean_email(self) -> str:
        """Validate that this email is not already registered for the event.

        When a duplicate is found, a signed resend token is attached to the
        form (``self.resend_token``) so the template can render a one-click
        link without exposing the registration UUID directly.

        :returns: The cleaned email value.
        :raises forms.ValidationError: If a registration with this email already exists for the event.
        """
        email = self.cleaned_data.get("email")
        instance = self.instance

        if email and self.event:
            duplicate = self.event.registrations.filter(email__iexact=email).exclude(pk=instance.pk).first()
            if duplicate:
                token = signing.dumps(str(duplicate.uuid), salt="resend-confirmation")
                resend_url = reverse("registration_resend", kwargs={"uuid": self.event.uuid}) + f"?t={token}"
                self.resend_token = resend_url
                raise forms.ValidationError("This email address is already registered for this event.")

        return email.lower() if email else email

    @staticmethod
    def _session_label(session: Session) -> str:
        """Format a session label with title and time range.

        :param session: The Session instance.
        :returns: Label string with title and times.
        """
        start = session.start_at.strftime("%H:%M")
        end = session.end_at.strftime("%H:%M")
        return f"{session.title} ({start}–{end})"

    def _resolve_private_sessions(self) -> list[Session]:
        """Return private sessions unlocked by matching invite codes.

        Each private session has its own form field.  A session is
        included when the submitted code matches its invite code.

        :returns: List of matching private Session instances.
        """
        matched: list[Session] = []
        for session in self.private_sessions:
            code = self.cleaned_data.get(f"invite_code_{session.pk}", "").strip()
            if code and code == session.invite_code:
                matched.append(session)
        return matched

    def save(self, commit: bool = True) -> Registration:
        """Save the registration with event, sessions, and dietary data.

        Required sessions are always assigned.  Optional sessions come
        from checkbox selection.  Private sessions are preserved from the
        existing registration and augmented with any newly unlocked ones.

        :param commit: Whether to save to the database.
        :returns: The Registration instance.
        """
        registration = super().save(commit=False)

        if self.event:
            registration.event = self.event

        registration.dietary = DietaryRequirements(
            diet=self.cleaned_data["diet"] or "normal",
            other=self.cleaned_data["dietary_other"],
        ).model_dump()

        if commit:
            registration.save()
            selected = list(self.cleaned_data.get("sessions", []))
            unlocked = self._resolve_private_sessions()
            all_sessions = self.required_sessions + selected + unlocked
            registration.sessions.set(all_sessions)

        return registration

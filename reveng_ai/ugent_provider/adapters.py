"""allauth social adapter for UGent sign-in."""

from typing import Any

from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.http import HttpRequest


class UGentSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Keep social signup open for UGent while local signup stays closed."""

    def is_open_for_signup(self, request: HttpRequest, sociallogin: SocialLogin) -> bool:
        """Allow account creation only through the UGent provider.

        :param request: The current HTTP request.
        :param sociallogin: The social login being completed.
        :returns: True for UGent, False otherwise.
        """
        return sociallogin.provider == "ugent"

    def is_email_verified(self, provider: Any, email: str) -> bool:
        """Treat UGent (Microsoft) addresses as verified.

        :param provider: The social provider.
        :param email: The email address from the provider.
        :returns: True for UGent, else the allauth default.
        """
        if provider.id == "ugent":
            return True
        return super().is_email_verified(provider, email)

"""allauth adapters: sign-up is closed unless the operator opens it (docs/adr/0007)."""

import logging
import smtplib
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core import context as allauth_context
from allauth.core import ratelimit
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.conf import settings
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.template.response import TemplateResponse

from housecairn.accounts import creation, services
from housecairn.accounts.models import User
from housecairn.accounts.services import Decision
from housecairn.core.links import external_url
from housecairn.core.prefix import in_application
from housecairn.core.redirects import has_safe_shape
from housecairn.instance.config import get_setting, instance_name

logger = logging.getLogger("housecairn.security")
mail_logger = logging.getLogger("housecairn.mail")


class MailDeliveryError(Exception):
    """The mail server did not take a message that allauth asked to send.

    Raised in place of the transport's own errors (refused connection, timeout, TLS failure,
    refused credentials, refused message), so that a view can answer the person instead of
    failing with a server error. The detail stays out of the message: it is in `__cause__`.
    """


# Links that go out in an email and that allauth builds from the request.
_EMAIL_LINKS = ("activate_url", "password_reset_url", "signup_url")


def on_site(url: str) -> str:
    """The URL on the public address of the instance (core.links).

    allauth builds the links of its emails from the Host header and the path prefix of
    the request that triggered them. `HOUSECAIRN_SITE_URL`, when set, replaces the host,
    so that a request cannot choose where a reset or verification link points, and the
    path is put under `HOUSECAIRN_URL_PREFIX` instead of the prefix of the request.
    """
    parts = urlsplit(url)
    base: str = get_setting("site_url") or urlunsplit((parts.scheme, parts.netloc, "", "", ""))
    return external_url(urlunsplit(("", "", parts.path, parts.query, parts.fragment)), base)


class AccountAdapter(DefaultAccountAdapter):  # type: ignore[misc]
    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return bool(get_setting("signup_open"))

    def save_user(self, request: HttpRequest, user: User, form: Any, commit: bool = True) -> Any:
        with creation.creating(creation.SIGNUP):
            return super().save_user(request, user, form, commit=commit)

    def send_mail(self, template_prefix: str, email: str, context: dict[str, Any]) -> None:
        for key in _EMAIL_LINKS:
            if isinstance(context.get(key), str):
                context[key] = on_site(context[key])
        # allauth's own steps, but for the send: a template that cannot be read is a defect
        # to see as one, not a mail server that failed.
        request = allauth_context.request
        rendered = {
            "request": request,
            "email": email,
            "current_site": get_current_site(request),
            **context,
        }
        message = self.render_mail(template_prefix, email, rendered)
        try:
            message.send()
        except (smtplib.SMTPException, OSError) as exc:
            # The type only: a server's reply can quote the address or the credentials.
            mail_logger.warning("Outgoing mail not delivered (%s)", type(exc).__name__)
            raise MailDeliveryError(type(exc).__name__) from exc

    def send_confirmation_mail(
        self, request: HttpRequest, emailconfirmation: Any, signup: bool
    ) -> None:
        """allauth's verification message; a failure gives the address its turn back.

        allauth spends the address's one verification message per cooldown before it
        sends. If the mail server then fails, the person would wait out a cooldown for a
        message that never left: the next try must be able to send it.
        """
        try:
            super().send_confirmation_mail(request, emailconfirmation, signup)
        except MailDeliveryError:
            address = emailconfirmation.email_address.email
            ratelimit.clear(request, action="confirm_email", key=address.lower())
            raise

    def send_notification_mail(
        self,
        template_prefix: str,
        user: Any,
        context: dict[str, Any] | None = None,
        email: str | None = None,
    ) -> None:
        """A security notice (password changed, primary address changed...) is best effort.

        The change it reports has been made: a mail server that fails must not undo it,
        nor answer the person with an error. The failure is already in the log
        (`send_mail`).
        """
        try:
            super().send_notification_mail(template_prefix, user, context, email)
        except MailDeliveryError:
            mail_logger.warning("Security notice not sent (%s)", template_prefix)

    def render_mail(
        self,
        template_prefix: str,
        email: str | list[str],
        context: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> EmailMessage:
        """allauth's message, with an HTML version of the same text in HouseCairn's layout.

        One source for both: the text of each message (translated) is shown as
        paragraphs, its links made clickable, under the name of HouseCairn.
        """
        message: EmailMessage = super().render_mail(template_prefix, email, context, headers)
        if isinstance(message, EmailMultiAlternatives) and not message.alternatives:
            html = render_to_string(
                "account/email/layout.html", {"subject": message.subject, "body": message.body}
            )
            message.attach_alternative(html, "text/html")
        return message

    def format_email_subject(self, subject: str) -> str:
        """The name of the instance, then the subject (docs/adr/0042).

        The name is a single line (`registry`), so it cannot add a header; Django also
        refuses a subject with a line break.
        """
        return f"{instance_name()}: {subject}"

    def can_mark_as_primary(self, email_address: Any) -> bool:
        """Only a verified address becomes the account's primary one (docs/adr/0020).

        allauth also lets an unverified address become primary while the account has
        no verified one; the primary address is then the account's address without
        proof, which an invitation link handed over by hand would trust. allauth
        65.21 calls no adapter method there: `accounts.views.EmailView` asks this one.
        """
        return bool(email_address.verified)

    def is_safe_url(self, url: str | None) -> bool:
        # Every `next` allauth reads (sign-in, sign-up, re-authentication, identity
        # providers) passes the rule shared with HouseCairn's own pages first (a safe shape,
        # under the path prefix of docs/adr/0055), then
        # allauth's host check. allauth 65.21 parses `next` with urlparse before
        # Django checks it, and urlparse raises ValueError on an address such as
        # "//[" (a server error on the sign-in page). Such an address is not safe.
        if not has_safe_shape(url) or not in_application(url or ""):
            return False
        try:
            return bool(super().is_safe_url(url))
        except ValueError:
            return False


def provider_identity(sociallogin: SocialLogin) -> tuple[str | None, bool]:
    """The address the identity provider asserts, and whether it says it is verified.

    Read from the claims themselves (userinfo, else the ID token), and only a
    JSON `true` counts as verified: a string such as "false" must not. Claims
    that are not a JSON object are ignored, so that a provider returning
    something else is refused rather than failing the sign-in.
    """
    data: Any = sociallogin.account.extra_data
    data = data if isinstance(data, dict) else {}
    candidates = (data.get("userinfo"), data.get("id_token"), data)
    claims: dict[str, Any] = next((c for c in candidates if isinstance(c, dict) and c), {})
    email = claims.get("email")
    if not isinstance(email, str) or not email.strip():
        return None, False
    return email.strip(), claims.get("email_verified") is True


def refuse(request: HttpRequest) -> ImmediateHttpResponse:
    logger.info("OIDC sign-in refused: no matching account and sign-up is closed")
    response = TemplateResponse(request, "accounts/oidc_signup_refused.html", status=403)
    return ImmediateHttpResponse(response.render())


class SocialAccountAdapter(DefaultSocialAccountAdapter):  # type: ignore[misc]
    """Called by allauth only for an identity that has no account yet."""

    def list_apps(
        self, request: HttpRequest | None, provider: str | None = None, client_id: str | None = None
    ) -> list[Any]:
        """The providers of the variables, then the enabled ones of the interface (ADR 0041).

        allauth's own table of apps is not used (its secrets are in clear): providers set
        in the interface come from `instance.providers`, read at each call.
        """
        from housecairn.instance import providers

        apps: list[Any] = super().list_apps(request, provider=provider, client_id=client_id)
        return apps + providers.social_apps(provider=provider, client_id=client_id)

    def populate_user(self, request: HttpRequest, sociallogin: SocialLogin, data: Any) -> Any:
        """allauth's suggested account, from the claims that are text only.

        allauth reads `name` and the other common claims as strings; a provider that sends
        an object or a list there would otherwise fail the sign-in (docs/adr/0045).
        """
        data = {key: value for key, value in dict(data).items() if isinstance(value, str)}
        return super().populate_user(request, sociallogin, data)

    def is_open_for_signup(self, request: HttpRequest, sociallogin: SocialLogin) -> bool:
        if services.oidc_signup_decision(*provider_identity(sociallogin)) is Decision.REFUSED:
            raise refuse(request)
        return True

    def save_user(self, request: HttpRequest, sociallogin: SocialLogin, form: Any = None) -> User:
        with creation.creating(creation.OIDC):
            return self._save_user(request, sociallogin, form)

    def _save_user(self, request: HttpRequest, sociallogin: SocialLogin, form: Any) -> User:
        email, verified = provider_identity(sociallogin)
        user: User = sociallogin.user
        decision = services.oidc_signup_decision(email, verified)
        if decision is Decision.BOOTSTRAP_ADMIN:
            try:
                return services.create_first_admin(
                    user, lambda: self._save_bootstrap(request, sociallogin, form, email)
                )
            except services.FirstAccountTakenError:
                # Someone else was first: the regular rules apply from now on.
                decision = services.oidc_signup_decision(email, verified)
        if decision is not Decision.MEMBER:
            raise refuse(request)
        user.is_staff = False
        user.is_superuser = False
        saved: User = super().save_user(request, sociallogin, form)
        # The provider vouched for the address: an invitation to the instance for it is used.
        if email and verified:
            from housecairn.instance.services import accept_for_identity

            accept_for_identity(saved)
        return saved

    def _save_bootstrap(
        self, request: HttpRequest, sociallogin: SocialLogin, form: Any, email: str | None
    ) -> User:
        saved: User = super().save_user(request, sociallogin, form)
        # The sign-up form could change the address: a pinned administrator
        # keeps the verified address the provider asserted.
        if settings.HOUSECAIRN_BOOTSTRAP_ADMIN_EMAIL and not (
            email and services.same_address(saved.email, email)
        ):
            raise refuse(request)
        return saved

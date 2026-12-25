"""Shared mechanism that limits web and API views to the user's homes."""

from typing import Any
from uuid import UUID

from allauth.core.internal import ratelimit
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import models
from django.http import HttpRequest, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.utils import translation
from django.utils.translation import gettext as _
from rest_framework import exceptions, status
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import exception_handler

from housecairn.accounts import services as account_services
from housecairn.apitokens.credentials import Credential, connection_of, credential_of
from housecairn.homes import emails, services, sso
from housecairn.homes.models import Home, Invitation
from housecairn.instance.config import get_setting


def homes_for_request(
    request: HttpRequest | Request, *, include_example: bool = False
) -> models.QuerySet[Home]:
    """Homes the request's user belongs to, narrowed by the API token if any.

    Includes homes that require a sign-in provider this session did not use:
    lists show them, locked. Anything that reads or changes a home goes
    through `HomeScopedMixin`, which only opens the others. The example home of the guide
    is left out unless `include_example=True` (docs/adr/0084).
    """
    restrict_to: list[UUID] | None = None
    credential = credential_of(request)
    if credential is Credential.API_TOKEN:
        restrict_to = list(request.auth.homes.values_list("id", flat=True))  # type: ignore[union-attr]
    elif credential is Credential.CONNECTION:
        connection = connection_of(request)
        assert connection is not None  # noqa: S101 - a connection credential has one
        restrict_to = list(connection.homes.values_list("id", flat=True))
    return services.homes_for(
        request.user, restrict_to=restrict_to, include_example=include_example
    )


def open_homes_for_request(request: HttpRequest | Request) -> models.QuerySet[Home]:
    """Homes this request may read and change (docs/adr/0021)."""
    return services.open_homes(homes_for_request(request), sso.signed_in_providers(request))


def active_homes_for_request(request: HttpRequest | Request) -> models.QuerySet[Home]:
    """Homes this request may open and that are not archived: what the lists cover.

    Today, the home selector, the calendar and the budget of all homes read this; a home
    opened by its address does not (an archived home stays readable and editable).
    """
    return services.active_homes(open_homes_for_request(request))


# The attribute of a request that holds the home its view opened from the address.
OPENED_HOME = "_housecairn_opened_home"


class HomeScopedMixin:
    """For web and API views alike: `get_homes()`, and `get_home()` from the URL.

    A home the user cannot see answers 404, never 403, so its existence does
    not leak. A home of the user that requires a sign-in provider this session
    did not use raises `SsoRequiredError` (403, with the provider to use).
    """

    request: Any
    kwargs: dict[str, Any]
    home_url_kwarg = "home_id"
    # Whether the home of the address may be the example home of the guide (docs/adr/0084):
    # the web pages of a home say yes, the API never does.
    include_example = False
    # What a request that changes something (any method but GET, HEAD and OPTIONS) may do in an
    # archived home (docs/adr/0089): nothing, unless the view names itself an exception here,
    # `True` for the whole view, or the names of its actions for an API view set. The
    # exceptions are bringing the home back, exporting it, deleting it, leaving it and taking
    # access away; each service still checks its own rule.
    archived_home_writes: bool | frozenset[str] = False

    def get_homes(self) -> models.QuerySet[Home]:
        return open_homes_for_request(self.request)

    def get_home(self, *, allow_locked: bool = False) -> Home:
        """The home from the URL; `allow_locked` skips the sign-in requirement.

        Only for what a member must always be able to do: leave the home, and
        lift a requirement whose provider the instance no longer offers.
        """
        home = get_object_or_404(
            homes_for_request(self.request, include_example=self.include_example),
            id=self.kwargs[self.home_url_kwarg],
        )
        if not allow_locked:
            services.check_open(home, sso.signed_in_providers(self.request))
            # The banner of an archived home (`homes_extras.archived_banner`) reads it here.
            setattr(self.request, OPENED_HOME, home)
        if self.request.method not in SAFE_METHODS and not self._writes_archived_home():
            services.check_not_archived(home)
        return home

    def _writes_archived_home(self) -> bool:
        allowed = self.archived_home_writes
        if isinstance(allowed, bool):
            return allowed
        return getattr(self, "action", None) in allowed

    def refuse_change_to_archived_home(self) -> None:
        """Before the view reads anything of a change: refuse it if the home is archived.

        Called first by every view of a home that changes something (the web in `dispatch`,
        the API in `check_permissions`), so that a body the view would refuse for another
        reason, or a row it would not find, still gets the refusal of an archived home: no
        route of a home writes in an archived one unless it is an exception (docs/adr/0089).
        """
        if (
            self.request.method in SAFE_METHODS
            or self.home_url_kwarg not in self.kwargs
            or self._writes_archived_home()
        ):
            return
        self.get_home()

    def check_permissions(self, request: Request) -> None:
        """DRF: the permissions of the view, then the rule of an archived home."""
        super().check_permissions(request)  # type: ignore[misc]
        self.refuse_change_to_archived_home()


class WebHomeScopedMixin(LoginRequiredMixin, HomeScopedMixin):
    """Web views: sign-in required, then the same scoping as the API.

    A home the person may open, read from the address, becomes the current home
    (`homes.current`): the sections then open on the home being looked at. These pages are
    the ones that may open the example home of the guide (docs/adr/0084).
    """

    include_example = True

    def get_home(self, *, allow_locked: bool = False) -> Home:
        home = super().get_home(allow_locked=allow_locked)
        if not allow_locked:
            from housecairn.homes import current

            current.remember(self.request, home)
        return home

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        try:
            if request.user.is_authenticated:
                self.refuse_change_to_archived_home()
            response: HttpResponseBase = super().dispatch(request, *args, **kwargs)
            return response
        except services.SsoRequiredError as exc:
            return sso_required_response(request, exc)
        except services.HomeArchivedError as exc:
            return home_archived_response(request, exc.home)


def home_archived_response(request: HttpRequest, home: Home) -> HttpResponse:
    """403: the home is archived, so read only; an owner is offered to bring it back."""
    response = TemplateResponse(
        request,
        "homes/archived_refused.html",
        {
            "home": home,
            "is_owner": services.is_owner(request.user, home),
            "archived_refused": True,
        },
        status=403,
    )
    return response.render()


def second_factor_required_response(
    request: HttpRequest, exc: services.SecondFactorRequiredError
) -> HttpResponse:
    """The home requires a second factor (docs/adr/0098): to the page that adds one.

    A page the person opens is sent there with the reason; an action or a fragment of a
    page gets the same reason and the link, with 403.
    """
    if request.method in SAFE_METHODS and not request.headers.get("HX-Request"):
        messages.warning(request, services.second_factor_message(exc.home))
        return redirect("mfa_index")
    response = TemplateResponse(
        request,
        "homes/second_factor_required.html",
        {
            "home": exc.home,
            "message": services.second_factor_message(exc.home),
            "is_owner": services.is_owner(request.user, exc.home),
        },
        status=403,
    )
    return response.render()


def sso_required_response(request: HttpRequest, exc: services.SsoRequiredError) -> HttpResponse:
    if isinstance(exc, services.SecondFactorRequiredError):
        return second_factor_required_response(request, exc)
    provider = sso.provider_named(exc.provider_id, request)
    declared = any(p.id == exc.provider_id for p in sso.declared_providers(request))
    response = TemplateResponse(
        request,
        "homes/sso_required.html",
        {
            "home": exc.home,
            "provider": provider,
            "provider_declared": declared,
            "is_owner": services.is_owner(request.user, exc.home),
        },
        status=403,
    )
    return response.render()


# The code of a home refused because the account has no second factor (docs/adr/0098).
SECOND_FACTOR_REQUIRED = "second_factor_required"


class SsoRequiredApiError(exceptions.PermissionDenied):
    default_code = "sso_required"


def archived_message() -> str:
    return _("This home is archived, so it is read only. A manager can bring it back.")


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """DRF exception handler: `SsoRequiredError` becomes a 403 naming the provider."""
    from housecairn.demo import mode

    if isinstance(exc, mode.DemoRefusedError):
        # What the demonstration mode refuses (docs/adr/0071), with its reason.
        return Response({"detail": exc.message, "code": "demo"}, status=status.HTTP_403_FORBIDDEN)
    code = getattr(exc, "housecairn_code", None)
    if isinstance(exc, exceptions.APIException) and isinstance(code, str):
        # The refusals of the sync API's boundary and transport rule (docs/adr/0078), and its
        # coded errors (`cursor_expired`, `home_gone`, docs/adr/0077).
        return Response({"detail": exc.detail, "code": code}, status=exc.status_code)
    if isinstance(exc, services.HomeArchivedError):
        # An archived home is read only (docs/adr/0089), for every role: the same code as the
        # results of a push to it.
        return Response(
            {"detail": archived_message(), "code": services.HOME_ARCHIVED},
            status=status.HTTP_403_FORBIDDEN,
        )
    if isinstance(exc, services.SecondFactorRequiredError):
        # Before `SsoRequiredError`, which it is a kind of (docs/adr/0098).
        return Response(
            {
                "detail": services.second_factor_message(exc.home),
                "code": SECOND_FACTOR_REQUIRED,
            },
            status=status.HTTP_403_FORBIDDEN,
        )
    if isinstance(exc, services.SsoRequiredError):
        return Response(
            {
                "detail": _("This home requires signing in through %(provider)s.")
                % {"provider": sso.provider_named(exc.provider_id).name},
                "code": "sso_required",
                "provider": exc.provider_id,
            },
            status=status.HTTP_403_FORBIDDEN,
        )
    if isinstance(exc, services.DeliveryFailedError):
        return Response(
            {
                "detail": _(
                    "The invitation is saved, but the email could not be sent. Send it again later."
                ),
                "code": "delivery_failed",
                "id": str(exc.invitation.pk),
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return exception_handler(exc, context)


# ---------- invitations: delivery and rate limits ----------


def site_url(request: HttpRequest | Request) -> str:
    """Scheme and host for links sent away from the site (docs/adr/0020)."""
    configured: str = get_setting("site_url")
    if configured:
        return configured
    return f"{request.scheme}://{request.get_host()}"


def delivery_for(request: HttpRequest | Request) -> services.Delivery:
    """Send invitations by email when the instance can; otherwise hand the link back."""
    if not account_services.email_is_configured():
        return services.Delivery()
    base = site_url(request)
    language = translation.get_language()

    def send(invitation: Invitation, raw: str) -> None:
        emails.send_invitation(invitation, emails.invitation_link(base, raw), language=language)

    return services.Delivery(send=send)


def invitation_link(request: HttpRequest | Request, raw: str) -> str:
    return emails.invitation_link(site_url(request), raw)


def allow(request: HttpRequest | Request, action: str, *, key: str | None = None) -> bool:
    """Consume one use of a rate limit of `ACCOUNT_RATE_LIMITS` (django-allauth).

    The client address is REMOTE_ADDR, set by ForwardedHeadersMiddleware from a
    trusted proxy only (docs/adr/0012). GET requests count too: opening an
    invitation link is what a guesser would repeat. The public helper of
    django-allauth skips GET, hence its internal function, pinned by the lock
    file and covered by tests/test_invitations.py.
    """
    django_request = request._request if isinstance(request, Request) else request
    user = request.user if request.user.is_authenticated else None
    usage = ratelimit.consume(
        django_request, app="allauth.account", action=action, user=user, key=key, limit_get=True
    )
    return usage is not None

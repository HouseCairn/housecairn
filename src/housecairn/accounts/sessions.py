"""How long a signed-in browser stays signed in, and the list of a person's sessions
(docs/adr/0095).

- A session ends after `HOUSECAIRN_SESSION_IDLE_DAYS` without a request, and in any case
  `HOUSECAIRN_SESSION_MAX_DAYS` after its sign-in, "Remember me" or not.
- Each session has its row of django-allauth's `usersessions`, so that the person sees it and
  can end it. Its client address is never kept: the row holds an unspecified address.
- Changing or resetting the password, or adding, removing or renewing a second factor, ends
  every other session of the person.

The tokens of the API and the connections of the mobile app are not sessions: nothing here
touches them.
"""

import time
from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import pre_save
from django.dispatch import receiver
from django.http import HttpRequest, HttpResponse

from housecairn.accounts.session_limits import DAY

# Keys of the session itself: when the person signed in, and when the session was last
# refreshed. They start with an underscore, like Django's own keys.
SIGNED_IN_AT = "_housecairn_signed_in_at"
SEEN_AT = "_housecairn_seen_at"
# A session is refreshed (its expiry pushed back, its last activity written) at most once in
# this many seconds: one write an hour, not one a request. The idle limit is exact to that.
REFRESH_SECONDS = 3600
# What the row of a session holds in place of the client address, which is not kept.
NO_ADDRESS = "0.0.0.0"  # noqa: S104 - a placeholder stored in a column, never bound


def max_seconds() -> int:
    return int(settings.HOUSECAIRN_SESSION_MAX_DAYS) * DAY


@receiver(user_logged_in, dispatch_uid="housecairn.accounts.sessions.start")
def start(sender: Any, request: HttpRequest | None, user: Any, **kwargs: Any) -> None:
    """Every sign-in, whatever its way (password, passkey, provider, first account)."""
    if request is None or not hasattr(request, "session"):
        return
    request.session[SIGNED_IN_AT] = int(time.time())
    # Not refreshed yet: the first request after the sign-in writes the row of the session,
    # also for the sign-ins that do not go through allauth (the first-account screen).
    request.session.pop(SEEN_AT, None)


def _no_address(sender: Any, instance: Any, **kwargs: Any) -> None:
    """The row of a session never keeps the client address (docs/adr/0095)."""
    instance.ip = NO_ADDRESS


def _end_others(
    sender: Any, request: HttpRequest | None = None, user: Any = None, **kwargs: Any
) -> None:
    if user is None and request is not None:
        user = getattr(request, "user", None)
    if user is not None and getattr(user, "pk", None) is not None:
        end_other_sessions(request, user)


def connect() -> None:
    """Called once the apps are ready (accounts.apps)."""
    from allauth.account import signals as account_signals
    from allauth.mfa import signals as mfa_signals
    from allauth.usersessions.models import UserSession

    pre_save.connect(
        _no_address, sender=UserSession, dispatch_uid="housecairn.accounts.sessions.no_address"
    )
    for name, signal in (
        ("password_changed", account_signals.password_changed),
        ("password_set", account_signals.password_set),
        ("password_reset", account_signals.password_reset),
        ("authenticator_added", mfa_signals.authenticator_added),
        ("authenticator_removed", mfa_signals.authenticator_removed),
        ("authenticator_reset", mfa_signals.authenticator_reset),
    ):
        signal.connect(_end_others, dispatch_uid=f"housecairn.accounts.sessions.{name}")


def _current_key(request: HttpRequest | None) -> str | None:
    session = getattr(request, "session", None)
    return session.session_key if session is not None else None


def end_other_sessions(request: HttpRequest | None, user: Any) -> int:
    """End every session of `user` but the one of `request`; returns how many."""
    from allauth.usersessions.adapter import get_adapter
    from allauth.usersessions.models import UserSession

    current = _current_key(request)
    others = [s for s in UserSession.objects.filter(user_id=user.pk) if s.session_key != current]
    get_adapter().end_sessions(others)
    return len(others)


def end_session(request: HttpRequest, user: Any, session_id: Any) -> bool:
    """End one session of `user`, never the current one; False if it is not one of theirs."""
    from allauth.usersessions.adapter import get_adapter
    from allauth.usersessions.models import UserSession

    try:
        pk = int(session_id)
    except (TypeError, ValueError):
        return False
    session = UserSession.objects.filter(user_id=user.pk, pk=pk).first()
    if session is None or session.session_key == _current_key(request):
        return False
    get_adapter().end_sessions([session])
    return True


def list_sessions(request: HttpRequest, user: Any) -> list[Any]:
    """The live sessions of `user`: the current one first, then by last activity."""
    from allauth.usersessions.models import UserSession

    current = _current_key(request)
    sessions = UserSession.objects.purge_and_list(user)
    return sorted(sessions, key=lambda s: (s.session_key != current, -s.last_seen_at.timestamp()))


_BROWSERS = (
    ("Edg/", "Edge"),
    ("OPR/", "Opera"),
    ("Firefox/", "Firefox"),
    ("FxiOS/", "Firefox"),
    ("CriOS/", "Chrome"),
    ("Chrome/", "Chrome"),
    ("Safari/", "Safari"),
)
_SYSTEMS = (
    ("Android", "Android"),
    ("iPhone", "iOS"),
    ("iPad", "iPadOS"),
    ("Windows", "Windows"),
    ("Mac OS X", "macOS"),
    ("CrOS", "ChromeOS"),
    ("Linux", "Linux"),
)


def device(user_agent: str) -> tuple[str, str]:
    """The browser and the system a user agent names, for the list only; empty if unknown."""
    ua = user_agent or ""
    browser = next((name for marker, name in _BROWSERS if marker in ua), "")
    system = next((name for marker, name in _SYSTEMS if marker in ua), "")
    return browser, system


class SessionLimitsMiddleware:
    """Signs out a session past its limits, and refreshes a live one once an hour.

    After `AuthenticationMiddleware`: it reads `request.user`. A signed-in session without its
    sign-in time was opened before this version: it is signed out once, so that every live
    session has its start and its row in the list, and can be ended from there.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and hasattr(request, "session"):
            self._check(request)
        return self.get_response(request)

    def _check(self, request: HttpRequest) -> None:
        session = request.session
        now = int(time.time())
        signed_in = session.get(SIGNED_IN_AT)
        if not isinstance(signed_in, int) or now - signed_in >= max_seconds():
            logout(request)
            return
        seen = session.get(SEEN_AT)
        if isinstance(seen, int) and now - seen < REFRESH_SECONDS:
            return
        # Modified, the session is saved with a new expiry: the idle limit starts again.
        session[SEEN_AT] = now
        from allauth.usersessions.models import UserSession

        UserSession.objects.create_from_request(request)

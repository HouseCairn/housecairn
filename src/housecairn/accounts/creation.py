"""Every account created writes `account.created` to the instance log, with its way in.

The entry is written by a `post_save` receiver of the user (`accounts/signals.py`), so that
no way of creating an account can skip it. The code that creates an account names its way
with `creating(...)`; an account created with no way named comes from the command line
(`manage.py createsuperuser`, a shell). The entry carries the way only, under `by`: the
actor is the new account, and nothing of the address or the name is copied.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

SIGNUP = "signup"
OIDC = "oidc"
SETUP_SCREEN = "setup_screen"
INSTANCE_INVITATION = "instance_invitation"
HOME_INVITATION = "home_invitation"
DEMO = "demo"
COMMAND = "command"
WAYS = (SIGNUP, OIDC, SETUP_SCREEN, INSTANCE_INVITATION, HOME_INVITATION, DEMO, COMMAND)

_way: ContextVar[str | None] = ContextVar("housecairn_account_creation_way", default=None)


@contextmanager
def creating(way: str) -> Iterator[None]:
    """Name the way of the accounts created inside the block.

    The outermost block wins: a sign-in provider's sign-up goes through allauth's account
    sign-up code too, and stays `oidc`.
    """
    if way not in WAYS:
        raise ValueError(f"Unknown way of creating an account: {way}")
    token = _way.set(_way.get() or way)
    try:
        yield
    finally:
        _way.reset(token)


def current_way() -> str:
    return _way.get() or COMMAND

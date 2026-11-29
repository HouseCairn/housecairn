"""Second factors of an account: what counts as one, and one use per code (docs/adr/0098).

A second factor is an authenticator app (TOTP) or a passkey or security key (WebAuthn).
Recovery codes alone are no second factor: they only stand in for one that is lost.
"""

from typing import Any

from allauth.core.internal.cryptokit import compare_user_code
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    format_hotp_value,
    hotp_value,
    yield_hotp_counters_from_time,
)
from allauth.mfa.utils import decrypt
from django.db import IntegrityError, models, transaction

from housecairn.accounts.models import TotpStep

SECOND_FACTOR_TYPES = (Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN)


def has_second_factor(user: Any) -> bool:
    """Whether the account has an authenticator app or a passkey, now."""
    if user is None or not user.is_authenticated:
        return False
    return bool(
        Authenticator.objects.filter(user_id=user.pk, type__in=SECOND_FACTOR_TYPES).exists()
    )


def homes_requiring(user: Any) -> models.QuerySet[Any]:
    """The homes of `user` that require a second factor, archived ones included."""
    from housecairn.homes import services as home_services  # homes import accounts

    return home_services.homes_for(user).filter(requires_second_factor=True)


def may_remove(authenticator: Authenticator) -> bool:
    """Whether the account may remove this authenticator.

    Not its last second factor while one of its homes requires one: the person would lock
    themselves out of that home. They add another factor first, or the owner lifts the rule.
    """
    if authenticator.type not in SECOND_FACTOR_TYPES:
        return True
    others = Authenticator.objects.filter(
        user_id=authenticator.user_id, type__in=SECOND_FACTOR_TYPES
    ).exclude(pk=authenticator.pk)
    if others.exists():
        return True
    return not homes_requiring(authenticator.user).exists()


def _step_of(secret: str, code: str) -> int | None:
    """The time step whose code `code` is, within the tolerance of django-allauth."""
    for step in yield_hotp_counters_from_time():
        if compare_user_code(actual=code, expected=format_hotp_value(hotp_value(secret, step))):
            return int(step)
    return None


def use_step(user_id: Any, step: int) -> bool:
    """Record `step` as used by the account; False if it, or a later one, already was.

    One conditional write, so two processes that accept the same code at the same moment
    cannot both succeed: the database decides, never the cache of one process.
    """
    with transaction.atomic():
        if TotpStep.objects.filter(user_id=user_id, step__lt=step).update(step=step):
            return True
        if TotpStep.objects.filter(user_id=user_id).exists():
            return False
        try:
            with transaction.atomic():
                TotpStep.objects.create(user_id=user_id, step=step)
        except IntegrityError:
            return False  # another process recorded this account's first step just now
    return True


def use_code(authenticator: Authenticator, code: str) -> bool:
    """Accept a code that django-allauth found valid only if its step was never used."""
    step = _step_of(decrypt(authenticator.data["secret"]), code)
    return step is not None and use_step(authenticator.user_id, step)


def note_activation(user: Any, secret: str, code: str) -> None:
    """The code that turned the app on is used too: it cannot sign in afterwards."""
    step = _step_of(secret, code)
    if step is not None:
        use_step(user.pk, step)

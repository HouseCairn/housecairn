"""Sign-ins, second factors, passkeys and passwords in the log of the account (docs/adr/0097).

The entries come from the signals of Django and of django-allauth, so that every way in
(the sign-in page, a passkey, a provider, the setup and invitation screens, the
administration site) is seen by one code. An entry never carries what was typed: no
password, no code, no address, no identifier of a provider account.
"""

from typing import Any

from allauth.account import signals as account_signals
from allauth.account.authentication import get_authentication_records
from allauth.account.utils import filter_users_by_email
from allauth.mfa import signals as mfa_signals
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.http import HttpRequest

from housecairn.accounts.models import User
from housecairn.audit import services
from housecairn.audit.models import AuditEvent, Scope

# What an authenticator of django-allauth is, as the log says it.
ADDED = {
    "totp": "mfa.totp_added",
    "recovery_codes": "mfa.recovery_codes_created",
    "webauthn": "passkey.added",
}
REMOVED = {
    "totp": "mfa.totp_removed",
    "recovery_codes": "mfa.recovery_codes_removed",
    "webauthn": "passkey.removed",
}


def sign_in_entry(request: HttpRequest | None, user: User) -> tuple[str, dict[str, Any]]:
    """The action and detail of a sign-in, from the steps allauth noted in the session.

    The first step says how the person came in (password, passkey, provider); a later
    second factor is its type. A sign-in with no step noted (a new account signed in
    right away) is a plain sign-in.
    """
    records = (
        [r for r in get_authentication_records(request, user) if not r.get("reauthenticated")]
        if request is not None and hasattr(request, "session")
        else []
    )
    if not records:
        return "signin.other", {}
    first = records[0]
    detail: dict[str, Any] = {}
    method = first.get("method")
    if method == "password":
        action = "signin.password"
    elif method == "socialaccount":
        action = "signin.sso"
        detail["provider"] = str(first.get("provider", ""))[:64]
    elif method == "mfa" and first.get("passwordless"):
        action = "signin.passkey"
    else:
        action = "signin.other"
    second = [r for r in records[1:] if r.get("method") == "mfa"]
    if second and action != "signin.passkey":
        detail["kind"] = str(second[-1].get("type", ""))
    return action, detail


@receiver(user_logged_in, dispatch_uid="housecairn.audit.signed_in")
def signed_in(sender: Any, request: HttpRequest | None, user: User, **kwargs: Any) -> None:
    action, detail = sign_in_entry(request, user)
    services.record_account(action, user, **detail)


@receiver(user_logged_out, dispatch_uid="housecairn.audit.signed_out")
def signed_out(sender: Any, request: HttpRequest | None, user: User | None, **kwargs: Any) -> None:
    # An erased account is signed out after its deletion: nothing is left to note.
    if isinstance(user, User) and user.pk is not None:
        services.record_account("signout", user)


@receiver(user_login_failed, dispatch_uid="housecairn.audit.sign_in_refused")
def sign_in_refused(
    sender: Any, credentials: dict[str, Any], request: HttpRequest | None = None, **kwargs: Any
) -> None:
    """A wrong password: counted by the hour in the log of the account it names, else in a
    count without address.

    Attempts refused by the rate limit never reach the check of the password, so they
    send no signal and write nothing (allauth's `login_failed` limit, docs/adr/0025).
    """
    typed = credentials.get("email") or credentials.get(User.USERNAME_FIELD) or ""
    users = filter_users_by_email(str(typed), prefer_verified=True) if typed else []
    if len(users) == 1:
        services.count_account_failure("signin.failed", users[0])
    else:
        services.count_unknown_failure()


@receiver(mfa_signals.authentication_failed, dispatch_uid="housecairn.audit.code_refused")
def code_refused(sender: Any, user: User, authenticator: Any, **kwargs: Any) -> None:
    """A wrong code of the second factor, or a wrong recovery code, counted by the hour."""
    services.count_account_failure("signin.code_failed", user, kind=str(authenticator.type))


@receiver(mfa_signals.authenticator_added, dispatch_uid="housecairn.audit.factor_added")
def factor_added(sender: Any, user: User, authenticator: Any, **kwargs: Any) -> None:
    action = ADDED.get(str(authenticator.type))
    if action:
        services.record_account(action, user)


@receiver(mfa_signals.authenticator_removed, dispatch_uid="housecairn.audit.factor_removed")
def factor_removed(sender: Any, user: User, authenticator: Any, **kwargs: Any) -> None:
    action = REMOVED.get(str(authenticator.type))
    if action:
        services.record_account(action, user)


@receiver(mfa_signals.authenticator_reset, dispatch_uid="housecairn.audit.codes_regenerated")
def codes_regenerated(sender: Any, user: User, authenticator: Any, **kwargs: Any) -> None:
    services.record_account("mfa.recovery_codes_regenerated", user)


@receiver(account_signals.password_changed, dispatch_uid="housecairn.audit.password_changed")
def password_changed(sender: Any, user: User, **kwargs: Any) -> None:
    services.record_account("password.changed", user)


@receiver(account_signals.password_set, dispatch_uid="housecairn.audit.password_set")
def password_set(sender: Any, user: User, **kwargs: Any) -> None:
    services.record_account("password.set", user)


@receiver(account_signals.password_reset, dispatch_uid="housecairn.audit.password_reset")
def password_reset(sender: Any, user: User, **kwargs: Any) -> None:
    services.record_account("password.reset", user)


@receiver(pre_delete, sender=User, dispatch_uid="housecairn.audit.forget_account_log")
def forget_account_log(sender: type[User], instance: User, **kwargs: Any) -> None:
    # The log of an account is about that account alone: it goes with it, where the entries
    # of homes and of the instance only lose the reference (docs/adr/0023).
    AuditEvent.objects.filter(scope=Scope.ACCOUNT, target_user=instance).delete()

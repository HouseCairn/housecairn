"""Writing and reading the audit log (docs/adr/0023)."""

from collections.abc import Iterable
from typing import Any
from uuid import UUID, uuid5

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.db import models, transaction
from django.utils import timezone

from housecairn.accounts import names
from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent, Scope
from housecairn.core.text import without_control_characters

# Keys `detail` may carry. A value is short and says nothing of a home's content.
ALLOWED_DETAIL = frozenset(
    {
        "role",
        "previous_role",
        "provider",
        "count",
        "by",
        "fields",
        "format",
        "setting",
        "old",
        "new",
        "title",
        "kind",
        "domain",
    }
)
TITLE_MAX_LENGTH = 120
# Namespace of the hourly entries that count sign-ins refused for unknown addresses.
UNKNOWN_FAILURES = UUID("6f1d3c2a-8b4e-5f70-9a1c-2d3e4f5a6b7c")
# Namespace of the hourly entries that count the refused sign-ins of one account.
ACCOUNT_FAILURES = UUID("3b8e5d71-2c4a-5e96-8f0b-7a1d9c6e4f25")
# Namespace of the account entries written once for their cause (a phone's sign-in expired).
ACCOUNT_ONCE = UUID("9c2f4e86-71d3-5a0b-8e65-4b1d7f3a2c90")


def record(
    action: str,
    *,
    actor: User | AnonymousUser | None = None,
    home_id: UUID | None = None,
    target: User | None = None,
    event_id: UUID | None = None,
    **detail: Any,
) -> AuditEvent:
    """Add an entry: of the home when `home_id` is given, else of the instance.

    `event_id`: the id of the entry, for an entry written once however often its cause is
    seen (a closing pushed by a phone, docs/adr/0077 need 7); by default a new one.
    """
    unknown = set(detail) - ALLOWED_DETAIL
    if unknown:
        raise ValueError(f"Audit detail may not carry: {', '.join(sorted(unknown))}")
    return AuditEvent.objects.create(
        **({} if event_id is None else {"id": event_id}),
        scope=Scope.HOME if home_id else Scope.INSTANCE,
        action=action,
        actor=actor if isinstance(actor, User) else None,
        target_user=target,
        home_id=home_id,
        detail=detail,
    )


def record_account(action: str, account: User, *, by_holder: bool = True, **detail: Any) -> None:
    """Add an entry to the log of an account (docs/adr/0097), read by that account only.

    `by_holder`: the holder of the account did it (a sign-in, a password changed); False
    for what someone else may have tried (a sign-in refused), which names no one.
    """
    unknown = set(detail) - ALLOWED_DETAIL
    if unknown:
        raise ValueError(f"Audit detail may not carry: {', '.join(sorted(unknown))}")
    AuditEvent.objects.create(
        scope=Scope.ACCOUNT,
        action=action,
        actor=account if by_holder else None,
        target_user=account,
        detail=detail,
    )


def record_account_once(action: str, account: User, *, about: object, **detail: Any) -> None:
    """Add an entry to the log of `account` the first time only, without an actor.

    `about` names what the entry is about (a connection): its identifier is derived from the
    action, the account and `about`, so that the same cause seen again, by any process, adds
    no row.
    """
    unknown = set(detail) - ALLOWED_DETAIL
    if unknown:
        raise ValueError(f"Audit detail may not carry: {', '.join(sorted(unknown))}")
    AuditEvent.objects.get_or_create(
        id=uuid5(ACCOUNT_ONCE, f"{action}:{account.pk}:{about}"),
        defaults={
            "scope": Scope.ACCOUNT,
            "action": action,
            "target_user": account,
            "detail": detail,
        },
    )


def _this_hour() -> str:
    return timezone.now().replace(minute=0, second=0, microsecond=0).isoformat()


def _count_in_hour(entry_id: UUID, **fields: Any) -> None:
    """Add one to the `count` of the entry `entry_id`, created with `fields` at its first.

    The identifier is derived from the hour (and from what the entry is about), so that
    two processes add to the same row. The detail keeps its other keys.
    """
    detail = dict(fields.pop("detail", {}))
    with transaction.atomic():
        entry, created = AuditEvent.objects.select_for_update().get_or_create(
            id=entry_id, defaults={**fields, "detail": {**detail, "count": 1}}
        )
        if not created:
            entry.detail = {**entry.detail, "count": int(entry.detail.get("count", 0)) + 1}
            entry.save(update_fields=["detail"])


def count_unknown_failure() -> None:
    """Count a refused sign-in for an address that has no account, in the instance log.

    One entry per hour carries the count (docs/adr/0097): the address is not kept, so the
    log tells nobody which addresses were tried, and a spray of addresses from many places
    adds to a number, not to the rows of the log.
    """
    _count_in_hour(
        uuid5(UNKNOWN_FAILURES, _this_hour()),
        scope=Scope.INSTANCE,
        action="signin.failed_unknown",
    )


def count_account_failure(action: str, account: User, *, kind: str = "") -> None:
    """Count a refused sign-in in the log of `account`: one entry per hour (docs/adr/0097).

    `action` is `signin.failed` (a wrong password) or `signin.code_failed` (a wrong code,
    with the `kind` of the second factor, one entry per kind). Whoever knows an address
    can make its sign-ins fail: counted by the hour, they add to a number instead of
    pushing the person's own sign-ins out of their log. The entry names no one.
    """
    if action not in ("signin.failed", "signin.code_failed"):
        raise ValueError(f"Not a refused sign-in: {action}")
    name = f"{action}:{account.pk}:{kind}:{_this_hour()}"
    _count_in_hour(
        uuid5(ACCOUNT_FAILURES, name),
        scope=Scope.ACCOUNT,
        action=action,
        target_user=account,
        detail={"kind": kind} if kind else {},
    )


def account_log(actor: User | AnonymousUser) -> models.QuerySet[AuditEvent]:
    """Entries of the signed-in person's own account; nobody else reads them."""
    if not isinstance(actor, User):
        raise PermissionDenied
    return AuditEvent.objects.filter(scope=Scope.ACCOUNT, target_user=actor)


def record_object(
    action: str, *, actor: User | AnonymousUser | None, home_id: UUID, title: object, **detail: Any
) -> AuditEvent:
    """Note an action on something of a home, named by its title and nothing else.

    The title is the name a person gave it (a room, a task); never a note, a cost, a file or
    a procedure. `fields` may list the names of what changed, never their values.
    """
    shown = without_control_characters(" ".join(str(title).split()))[:TITLE_MAX_LENGTH]
    return record(action, actor=actor, home_id=home_id, title=shown, **detail)


def home_log(actor: User | AnonymousUser, home_id: UUID) -> models.QuerySet[AuditEvent]:
    """Entries of a home, for its owners only."""
    from housecairn.homes.models import Membership, Role

    owner = (
        actor.is_authenticated
        and Membership.objects.filter(home_id=home_id, user=actor, role=Role.OWNER).exists()
    )
    if not owner:
        raise PermissionDenied
    return AuditEvent.objects.filter(scope=Scope.HOME, home_id=home_id).select_related(
        "actor", "target_user"
    )


def instance_log(actor: User | AnonymousUser) -> models.QuerySet[AuditEvent]:
    """Entries of the instance, for its administrators only; never a home's."""
    from housecairn.accounts.services import is_instance_admin

    if not is_instance_admin(actor):
        raise PermissionDenied
    return AuditEvent.objects.filter(scope=Scope.INSTANCE).select_related("actor", "target_user")


def name_people(entries: Iterable[AuditEvent]) -> list[AuditEvent]:
    """Give each entry the names of its actor and target, told apart across the list.

    Two people who look the same on screen (same name, whatever the case or the filler
    characters) show their address in brackets, as in the other lists (docs/adr/0045).
    The names are `actor_label` and `target_label`, empty for nobody.
    """
    found = list(entries)
    people = {
        user.pk: user
        for entry in found
        for user in (entry.actor, entry.target_user)
        if user is not None
    }
    shown = names.labels(people.values())
    for entry in found:
        entry.actor_label = shown[entry.actor.pk] if entry.actor else ""  # type: ignore[attr-defined]
        entry.target_label = shown[entry.target_user.pk] if entry.target_user else ""  # type: ignore[attr-defined]
    return found

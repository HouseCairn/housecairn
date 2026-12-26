"""Business rules about homes, households and invitations (docs/adr/0002, 0006, 0020, 0021).

Web views and API views call these functions; neither holds rules of its own.
"""

import hashlib
import logging
import secrets
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, cast
from uuid import UUID

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, models, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from housecairn.accounts import creation
from housecairn.accounts.models import User
from housecairn.audit import models as audit_models
from housecairn.audit import services as audit
from housecairn.demo import mode
from housecairn.homes import files, sso
from housecairn.homes.models import (
    DETAIL_FIELDS,
    WRITE_ROLES,
    Hemisphere,
    Home,
    Invitation,
    Membership,
    Role,
)
from housecairn.instance.config import get_setting
from housecairn.sync import rows as sync_rows

AnyUser = User | AnonymousUser

INVITATION_PREFIX = "hci_"

logger = logging.getLogger("housecairn.mail")


class DeliveryFailedError(Exception):
    """The invitation exists but its email could not be sent (docs/adr/0020).

    The link was never shown to anybody and only its digest is kept: sending the
    invitation again makes a new one.
    """

    def __init__(self, invitation: Any) -> None:
        super().__init__("invitation email not sent")
        self.invitation = invitation


def deliver(
    invitation: Any, raw: str, send: Callable[[Any, str], None] | None
) -> tuple[Any, str | None]:
    """Send the link by email, outside any transaction of ours.

    A mail server that is down must neither undo the invitation nor become a
    server error: it is logged, without the address, and reported to the caller.
    """
    if send is None:
        return invitation, raw
    try:
        send(invitation, raw)
    except Exception as exc:
        logger.warning("invitation email not sent: %s", type(exc).__name__)
        raise DeliveryFailedError(invitation) from exc
    return invitation, None


class SsoRequiredError(Exception):
    """The home requires a sign-in through a provider this session did not use."""

    def __init__(self, home: Home) -> None:
        super().__init__(home.required_provider)
        self.home = home
        self.provider_id = home.required_provider


class SecondFactorRequiredError(SsoRequiredError):
    """The home requires a second factor and the account has none (docs/adr/0098).

    A kind of `SsoRequiredError`, so that whatever refuses a home locked behind a provider
    refuses this one too; the pages and the API answers tell the two apart.
    """

    def __init__(self, home: Home) -> None:
        super().__init__(home)
        self.provider_id = ""


def second_factor_message(home: Home) -> str:
    """Why a home requiring a second factor did not open, and what to do (docs/adr/0098)."""
    return _(
        "%(home)s opens only for accounts with a second factor. Add an authenticator app "
        "or a passkey, then open the home again."
    ) % {"home": home.name}


def homes_for(
    user: AnyUser,
    *,
    restrict_to: Iterable[UUID] | None = None,
    include_example: bool = False,
) -> models.QuerySet[Home]:
    """Homes the user belongs to; optionally only those in `restrict_to`.

    This is the single entry point that limits every query to the user's homes. The example
    home of the interactive guide is left out unless the caller says `include_example=True`
    (docs/adr/0084): only the web pages of the example home itself and the guide do.
    """
    if not user.is_authenticated or not user.is_active:
        return Home.objects.none()
    member_of = Membership.objects.filter(user=user).values("home_id")
    homes = Home.objects.filter(id__in=member_of)
    if restrict_to is not None:
        homes = homes.filter(id__in=list(restrict_to))
    return homes if include_example else real_homes(homes)


def real_homes(homes: models.QuerySet[Home]) -> models.QuerySet[Home]:
    """Of `homes`, those that are not the example home of the guide (docs/adr/0084).

    The one filter of the rule "an example home never leaves its device": `homes_for` applies
    it, and so does every read of the homes that does not go through `homes_for`.
    """
    return homes.filter(is_example=False)


def open_homes(homes: models.QuerySet[Home], providers: frozenset[str]) -> models.QuerySet[Home]:
    """Of `homes`, those whose sign-in rules `providers` satisfies (docs/adr/0021, 0098).

    `providers` is what `sso.signed_in_providers` returns; a plain frozenset has no second
    factor, so it opens no home that requires one.
    """
    homes = homes.filter(models.Q(required_provider="") | models.Q(required_provider__in=providers))
    if not sso.has_second_factor(providers):
        homes = homes.filter(requires_second_factor=False)
    return homes


def active_homes(homes: models.QuerySet[Home]) -> models.QuerySet[Home]:
    """Of `homes`, those not archived: what the lists, Today and the reminders cover (ADR 0079).

    Reading or exporting a home opened by its address does not go through here: an archived
    home stays readable, and read only (`can_write`, docs/adr/0089).
    """
    return homes.filter(archived_at__isnull=True)


def is_open(home: Home, providers: frozenset[str]) -> bool:
    if home.required_provider and home.required_provider not in providers:
        return False
    return not home.requires_second_factor or sso.has_second_factor(providers)


def check_open(home: Home, providers: frozenset[str]) -> None:
    """Refuse a home whose rules this sign-in does not meet: the provider first, as it comes
    first when signing in, then the second factor."""
    if home.required_provider and home.required_provider not in providers:
        raise SsoRequiredError(home)
    if home.requires_second_factor and not sso.has_second_factor(providers):
        raise SecondFactorRequiredError(home)


def role_of(user: AnyUser, home: Home) -> Role | None:
    if not user.is_authenticated:
        return None
    membership = Membership.objects.filter(user=user, home=home).first()
    return Role(membership.role) if membership else None


# The code of a change refused because its home is archived (docs/adr/0089): in the answers of
# the API, and in the results of a push of the sync API.
HOME_ARCHIVED = "home_archived"


class HomeArchivedError(PermissionDenied):
    """A change to an archived home, which is read only (docs/adr/0089)."""

    def __init__(self, home: Home) -> None:
        super().__init__("home archived")
        self.home = home


def check_not_archived(home: Home) -> None:
    """Refuse a change to an archived home, whatever the role (docs/adr/0089)."""
    if home.archived_at is not None:
        raise HomeArchivedError(home)


def writes_by_role(user: AnyUser, home: Home) -> bool:
    """Whether the role of `user` in `home` is one that writes, archived or not.

    What decides what a person sees (every report, docs/adr/0086), never whether they may
    change something now: that is `can_write`.
    """
    return role_of(user, home) in WRITE_ROLES


def can_write(user: AnyUser, home: Home) -> bool:
    """Whether `user` may change the content of `home` now.

    A role that writes, in a home that is not archived: an archived home is read only for
    everyone, its owners included, until an owner brings it back (docs/adr/0089).
    """
    return home.archived_at is None and writes_by_role(user, home)


def is_owner(user: AnyUser, home: Home) -> bool:
    return role_of(user, home) == Role.OWNER


def _require_owner(user: AnyUser, home: Home) -> None:
    if not is_owner(user, home):
        raise PermissionDenied


def create_home(
    owner: User,
    *,
    name: str,
    currency: str = "EUR",
    hemisphere: str = Hemisphere.NORTH,
    home_id: UUID | None = None,
) -> Home:
    """A new home, `owner` its owner. `home_id`: the id a phone made (docs/adr/0077)."""
    return _create(owner, name, currency, hemisphere, home_id, is_example=False)


def create_example_home(owner: User, *, name: str, currency: str, hemisphere: str) -> Home:
    """The example home of the interactive guide (docs/adr/0084), marked as such.

    Only `guide.services.create_example_home` calls it: no form, no API field and no sync
    operation sets the mark.
    """
    return _create(owner, name, currency, hemisphere, None, is_example=True)


@transaction.atomic
def _create(
    owner: User,
    name: str,
    currency: str,
    hemisphere: str,
    home_id: UUID | None,
    *,
    is_example: bool,
) -> Home:
    home = Home(name=name, currency=currency, hemisphere=hemisphere, is_example=is_example)
    if home_id is not None:
        home.id = home_id
    home.full_clean()
    sync_rows.save(home)
    Membership.objects.create(home=home, user=owner, role=Role.OWNER)
    audit.record("home.created", actor=owner, home_id=home.id)
    return home


@transaction.atomic
def update_home(actor: AnyUser, home: Home, **changes: Any) -> Home:
    if not can_write(actor, home):
        raise PermissionDenied
    allowed = {"name", "currency", "hemisphere", *DETAIL_FIELDS}
    unknown = set(changes) - allowed
    if unknown:
        raise ValueError(f"Cannot change: {', '.join(sorted(unknown))}")
    moved = "hemisphere" in changes and changes["hemisphere"] != home.hemisphere
    for field, value in changes.items():
        setattr(home, field, value)
    home.full_clean()
    sync_rows.save(home, update_fields=[*changes, "updated_at"])
    if moved:
        # The predefined seasons of the tasks follow the hemisphere (docs/adr/0045).
        from housecairn.tasks import services as task_services  # imported late: tasks import homes

        task_services.resync_seasons(home)
    return home


def set_required_provider(
    actor: AnyUser,
    home: Home,
    provider_id: str,
    *,
    declared: Iterable[str],
    signed_in_with: frozenset[str],
) -> Home:
    """Require (or, with "", stop requiring) a sign-in provider for this home.

    Only an owner may, only for a provider the instance declares, and only from
    a session signed in through that provider: an owner cannot lock the home
    against the session that sets the rule, nor name a provider nobody can use.
    """
    _require_owner(actor, home)
    check_not_archived(home)  # who may open it waits until it is back (docs/adr/0089)
    if provider_id:
        if provider_id not in set(declared):
            raise ValidationError(_("This sign-in provider is not offered by this server."))
        if provider_id not in signed_in_with:
            raise ValidationError(
                _("Sign in through this provider first, then require it for the home.")
            )
    home.required_provider = provider_id
    sync_rows.save(home, update_fields=["required_provider", "updated_at"])
    if provider_id:
        audit.record("sso.required", actor=actor, home_id=home.id, provider=provider_id)
    else:
        audit.record("sso.lifted", actor=actor, home_id=home.id)
    return home


def set_second_factor_requirement(
    actor: AnyUser, home: Home, required: bool, *, signed_in_with: frozenset[str]
) -> Home:
    """Require (or stop requiring) a second factor of every member of this home (ADR 0098).

    Only an owner may, and only one whose account has a second factor: an owner cannot
    lock the home against themselves. Setting what is already set changes nothing and
    records nothing.
    """
    _require_owner(actor, home)
    check_not_archived(home)  # who may open it waits until it is back (docs/adr/0089)
    if required and not sso.has_second_factor(signed_in_with):
        raise ValidationError(
            _(
                "Add a second factor to your account first, an authenticator app or a "
                "passkey, then require one for the home."
            )
        )
    if home.requires_second_factor == required:
        return home
    home.requires_second_factor = required
    sync_rows.save(home, update_fields=["requires_second_factor", "updated_at"])
    audit.record(
        "second_factor.required" if required else "second_factor.lifted",
        actor=actor,
        home_id=home.id,
    )
    return home


def lift_unavailable_requirement(actor: AnyUser, home: Home, *, declared: Iterable[str]) -> Home:
    """Stop requiring a sign-in provider the instance no longer offers.

    The way out when the administrator removes a provider from the
    configuration: nobody could otherwise open the home to change the rule. An
    owner only, and only for a provider that is gone: a provider that is still
    offered keeps its protection (docs/adr/0021).
    """
    _require_owner(actor, home)
    if not home.required_provider or home.required_provider in set(declared):
        raise ValidationError(_("This home's sign-in provider is still offered by this server."))
    home.required_provider = ""
    sync_rows.save(home, update_fields=["required_provider", "updated_at"])
    audit.record("sso.lifted", actor=actor, home_id=home.id)
    return home


def lift_all_unavailable_requirements(*, declared: Iterable[str]) -> int:
    """Instance-wide version for the administrator: how many homes were freed.

    Names no home and reads none: it only clears a rule that points at a provider
    that no longer exists.
    """
    return sync_rows.update_queryset(
        Home.objects.exclude(required_provider="").exclude(required_provider__in=list(declared)),
        required_provider="",
        updated_at=timezone.now(),
    )


# ---------- archiving ----------


@transaction.atomic
def archive_home(actor: AnyUser, home: Home) -> Home:
    """An owner archives the home: listed apart, no reminder, an empty calendar feed.

    Nothing is deleted; the home is read only until an owner brings it back (docs/adr/0079,
    0089). Archiving a home that is archived already changes nothing and records nothing.
    """
    _require_owner(actor, home)
    if home.archived_at is None:
        home.archived_at = timezone.now()
        sync_rows.save(home, update_fields=["archived_at", "updated_at"])
        audit.record(
            "home.archived", actor=actor if isinstance(actor, User) else None, home_id=home.id
        )
    return home


@transaction.atomic
def unarchive_home(actor: AnyUser, home: Home) -> Home:
    """An owner brings the home back: it is listed again and its reminders resume."""
    _require_owner(actor, home)
    if home.archived_at is not None:
        home.archived_at = None
        sync_rows.save(home, update_fields=["archived_at", "updated_at"])
        audit.record(
            "home.unarchived", actor=actor if isinstance(actor, User) else None, home_id=home.id
        )
    return home


# ---------- deletion ----------


@transaction.atomic
def erase_home(home: Home) -> None:
    """Delete a home and everything that hangs off it, for good (docs/adr/0023).

    Rows go by cascade, soft-deleted ones included, and so does the change log of the
    sync API; so do the home's entries in its audit log and, when files exist, its
    directory of files. An API token left with no home is revoked. What remains is a
    count in the instance log, and one row in the table of erased homes, written first
    with the connected apps bound to the home, so that the sync API can say it is gone
    (docs/adr/0077).
    """
    from housecairn.apitokens.models import ApiToken
    from housecairn.sync import erased

    home_id = home.pk
    tokens = list(ApiToken.objects.filter(homes=home).values_list("pk", flat=True))
    erased.record_erased(home_id)
    Home.all_objects.filter(pk=home_id).delete()
    audit_models.AuditEvent.objects.filter(home_id=home_id).delete()
    ApiToken.objects.filter(pk__in=tokens, homes__isnull=True, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )
    transaction.on_commit(lambda: files.erase_home_files(home_id))


@transaction.atomic
def delete_home(actor: AnyUser, home: Home, *, confirmation: str) -> None:
    """An owner deletes the home, for good, after typing its name.

    The confirmation is the name as it is shown: a typo, or a request that does
    not know the name (a script run by mistake), changes nothing. There is no
    grace period: the specification asks for a definitive deletion, so the
    owner is told to export first (docs/administration/data.md).

    The example home of the guide (docs/adr/0084) is handed to `guide.services.remove_example`,
    which waives the typed name and nothing else: a real home keeps it.
    """
    _require_owner(actor, home)
    if home.is_example:
        from housecairn.guide import (
            services as guide_services,
        )  # imported late: guide imports homes

        guide_services.remove_example(cast(User, actor), home)
        return
    if confirmation.strip() != home.name.strip():
        raise ValidationError(_("Type the exact name of the home to delete it."))
    erase_home(home)
    audit.record("home.deleted", actor=actor if isinstance(actor, User) else None)


# ---------- household ----------


def members(home: Home) -> models.QuerySet[Membership]:
    """Active members of the home, owners first."""
    order = models.Case(
        models.When(role=Role.OWNER, then=0),
        models.When(role=Role.MEMBER, then=1),
        default=2,
    )
    return (
        Membership.objects.filter(home=home).select_related("user").order_by(order, "user__email")
    )


def _lock_memberships(home: Home) -> list[Membership]:
    """Lock the home's memberships for the rest of the transaction."""
    return list(Membership.objects.select_for_update().filter(home=home))


def _check_an_owner_remains(memberships: list[Membership]) -> None:
    if not any(m.role == Role.OWNER for m in memberships):
        raise ValidationError(
            _("A home needs at least one manager: make another member manager first.")
        )


@transaction.atomic
def change_role(actor: AnyUser, membership: Membership, role: Role | str) -> Membership:
    """An owner changes the role of a member, themselves included."""
    new_role = Role(role)
    home = membership.home
    _require_owner(actor, home)
    check_not_archived(home)  # who may open it waits until it is back (docs/adr/0089)
    locked = _lock_memberships(home)
    target = next((m for m in locked if m.pk == membership.pk), None)
    if target is None:
        raise Membership.DoesNotExist
    previous = target.role
    target.role = new_role
    _check_an_owner_remains(locked)
    target.save(update_fields=["role", "updated_at"])
    if (previous in WRITE_ROLES) != (new_role in WRITE_ROLES):
        # A read-only member is given their own reports only (docs/adr/0086): what their phones
        # hold no longer matches, they start again from the snapshot.
        from housecairn.sync import changes as sync_changes

        sync_changes.view_changed(home, target.user_id)
    audit.record(
        "member.role_changed",
        actor=actor,
        home_id=home.id,
        target=target.user,
        role=str(new_role),
        previous_role=str(previous),
    )
    return target


@transaction.atomic
def remove_member(actor: AnyUser, membership: Membership) -> None:
    """An owner removes a member; anyone may remove themselves (leaving)."""
    home = membership.home
    if membership.user_id != getattr(actor, "pk", None):
        _require_owner(actor, home)
    locked = _lock_memberships(home)
    target = next((m for m in locked if m.pk == membership.pk), None)
    if target is None:
        raise Membership.DoesNotExist
    _check_an_owner_remains([m for m in locked if m.pk != target.pk])
    target.soft_delete()
    audit.record(
        "member.left" if target.user_id == getattr(actor, "pk", None) else "member.removed",
        actor=actor,
        home_id=home.id,
        target=target.user,
    )


def leave_home(actor: User, home: Home) -> None:
    membership = Membership.objects.filter(home=home, user=actor).first()
    if membership is None:
        raise Membership.DoesNotExist
    remove_member(actor, membership)


@transaction.atomic
def transfer_ownership(actor: User, home: Home, to: Membership) -> Membership:
    """The acting owner makes another member owner and becomes a member."""
    _require_owner(actor, home)
    check_not_archived(home)  # who may open it waits until it is back (docs/adr/0089)
    locked = _lock_memberships(home)
    target = next((m for m in locked if m.pk == to.pk), None)
    mine = next((m for m in locked if m.user_id == actor.pk), None)
    if target is None or mine is None:
        raise Membership.DoesNotExist
    if target.pk == mine.pk:
        raise ValidationError(_("Choose another member of the home."))
    target.role = Role.OWNER
    mine.role = Role.MEMBER
    target.save(update_fields=["role", "updated_at"])
    mine.save(update_fields=["role", "updated_at"])
    audit.record("ownership.transferred", actor=actor, home_id=home.id, target=target.user)
    return target


# ---------- invitations ----------


def hash_invitation(raw: str) -> str:
    """SHA-256, as for API tokens: the secret has 256 bits of entropy."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _new_secret() -> tuple[str, str]:
    raw = INVITATION_PREFIX + secrets.token_urlsafe(32)
    return raw, hash_invitation(raw)


def _lifetime() -> timedelta:
    return timedelta(days=get_setting("invitation_lifetime_days"))


def pending_invitations(home: Home) -> models.QuerySet[Invitation]:
    return Invitation.objects.filter(
        home=home, accepted_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now()
    ).order_by("-sent_at")


def same_address(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


@dataclass(frozen=True)
class Delivery:
    """How an invitation reaches its recipient.

    `send(invitation, raw)` sends the link by email; without it the link is
    returned once to the person who invites, to pass on themselves.
    """

    send: Callable[[Invitation, str], None] | None = None


def invite(
    actor: User, home: Home, *, email: str, role: Role | str, delivery: Delivery
) -> tuple[Invitation, str | None]:
    """Invite an address to the home with a role.

    Returns the invitation and, when it was not sent by email, its link secret
    (shown once). The answer does not depend on whether an account uses the
    address, so inviting cannot be used to find out who has an account. The
    email goes out after the invitation is saved: if it fails, the invitation
    stays and `DeliveryFailedError` says so. A demo server sends no email: there,
    only an invitation by link is made (docs/adr/0071).
    """
    _require_owner(actor, home)
    check_not_archived(home)  # who may open it waits until it is back (docs/adr/0089)
    if home.is_example:
        # Only its maker is in the example home of the guide (docs/adr/0084).
        raise ValidationError(_("The example home has no other member."))
    if delivery.send is not None:
        mode.refuse(mode.nothing_sent())
    address = email.strip()
    new_role = Role(role)
    with transaction.atomic():
        if any(same_address(m.user.email, address) for m in members(home)):
            raise ValidationError(_("This person is already a member of the home."))
        _retire_expired(home, address)
        if any(same_address(i.email, address) for i in pending_invitations(home)):
            raise ValidationError(
                _("An invitation to this address is already pending; send it again instead.")
            )
        raw, digest = _new_secret()
        now = timezone.now()
        invitation = Invitation(
            home=home,
            email=address,
            role=new_role,
            invited_by=actor,
            digest=digest,
            expires_at=now + _lifetime(),
            sent_at=now,
            delivered_by_email=delivery.send is not None,
        )
        invitation.full_clean(exclude=["digest"])
        try:
            with transaction.atomic():
                invitation.save()
        except IntegrityError as exc:
            # Two simultaneous invitations to one address: the database settled it.
            raise ValidationError(
                _("An invitation to this address is already pending; send it again instead.")
            ) from exc
        audit.record("invitation.sent", actor=actor, home_id=home.id, role=str(new_role))
    return deliver(invitation, raw, delivery.send)


def _retire_expired(home: Home, address: str) -> None:
    """Revoke the home's lapsed invitations to this address, so it can be invited again.

    A lapsed invitation opens nothing; it would otherwise keep the one-pending
    rule of the database (`unique_pending_invitation`) from letting a new one in.
    """
    now = timezone.now()
    Invitation.objects.filter(
        home=home,
        email__iexact=address,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
        expires_at__lte=now,
    ).update(revoked_at=now)


def resend_invitation(
    actor: User, invitation: Invitation, *, delivery: Delivery
) -> tuple[Invitation, str | None]:
    """A new link and a new expiry; the previous link stops working."""
    _require_owner(actor, invitation.home)
    check_not_archived(invitation.home)  # who may open it waits until it is back (docs/adr/0089)
    if delivery.send is not None:
        mode.refuse(mode.nothing_sent())
    if invitation.accepted_at is not None or invitation.revoked_at is not None:
        raise ValidationError(_("This invitation was already accepted or revoked."))
    raw, digest = _new_secret()
    now = timezone.now()
    invitation.digest = digest
    invitation.sent_at = now
    invitation.expires_at = now + _lifetime()
    invitation.delivered_by_email = delivery.send is not None
    with transaction.atomic():
        invitation.save(
            update_fields=["digest", "sent_at", "expires_at", "delivered_by_email", "updated_at"]
        )
        audit.record("invitation.resent", actor=actor, home_id=invitation.home_id)
    return deliver(invitation, raw, delivery.send)


def revoke_invitation(actor: User, invitation: Invitation) -> None:
    _require_owner(actor, invitation.home)
    if invitation.revoked_at is None and invitation.accepted_at is None:
        with transaction.atomic():
            invitation.revoked_at = timezone.now()
            invitation.save(update_fields=["revoked_at", "updated_at"])
            audit.record("invitation.revoked", actor=actor, home_id=invitation.home_id)


def find_invitation(raw: str) -> Invitation | None:
    """The pending invitation matching this link secret, or None.

    Unknown, accepted, revoked and expired links give the same None: whoever
    holds a dead link learns nothing more from it.
    """
    if not isinstance(raw, str) or not raw.startswith(INVITATION_PREFIX) or len(raw) > 200:
        return None
    invitation: Invitation | None = (
        Invitation.objects.select_related("home").filter(digest=hash_invitation(raw)).first()
    )
    if invitation is None or not invitation.is_pending or invitation.home.deleted_at is not None:
        return None
    return invitation


def has_pending_invitation(email: str) -> bool:
    """Whether some home has a pending invitation for this address."""
    return any(
        same_address(i.email, email)
        for i in Invitation.objects.filter(
            email__iexact=email.strip(),
            accepted_at__isnull=True,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        )
    )


@transaction.atomic
def accept_invitation(user: User, raw: str) -> Membership:
    """Join the home of the invitation, which is then used up.

    The account's address must be the invited one: a forwarded or stolen link
    is of no use to another account. Someone already a member keeps their role.
    A link that went by email proves the address; a link handed over by hand
    proves nothing, so the account must have verified the address itself
    (docs/adr/0020): otherwise anyone could declare it and use the link.
    """
    invitation = find_invitation(raw)
    if invitation is None:
        raise Invitation.DoesNotExist
    # Lock the row: of two simultaneous acceptances, only one uses it.
    invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
    if not invitation.is_pending or invitation.home.is_example:
        # An example home has no other member (docs/adr/0084): such a link is a dead one.
        raise Invitation.DoesNotExist
    # What gives access waits until the home is back (docs/adr/0089): the invitation is kept,
    # unused, and works again once an owner brings the home back.
    check_not_archived(invitation.home)
    if not same_address(user.email, invitation.email):
        raise PermissionDenied(_("This invitation is for another email address."))
    if invitation.delivered_by_email:
        # The link reached the mailbox of that address and nobody else saw it:
        # whoever opens it with this address proves the address (docs/adr/0020).
        verify_address(user, invitation.email)
    elif not has_verified_address(user, invitation.email):
        raise UnverifiedAddressError(
            _("Verify this address in your account first, then open the link again.")
        )
    membership: Membership | None = Membership.objects.filter(
        home=invitation.home, user=user
    ).first()
    if membership is None:
        membership = Membership.objects.create(
            home=invitation.home, user=user, role=invitation.role
        )
        # A phone bound to the home before the person left it holds what they saw then
        # (docs/adr/0086): it starts again from the snapshot of their new role.
        from housecairn.sync import changes as sync_changes

        sync_changes.view_changed(invitation.home, user.pk)
    invitation.accepted_at = timezone.now()
    invitation.accepted_by = user
    invitation.save(update_fields=["accepted_at", "accepted_by", "updated_at"])
    audit.record(
        "invitation.accepted", actor=user, home_id=invitation.home_id, role=str(membership.role)
    )
    return membership


class UnverifiedAddressError(PermissionDenied):
    """The account has the invited address but has not verified it (docs/adr/0020)."""


def has_verified_address(user: User, address: str) -> bool:
    """Whether this account has verified this address, case ignored."""
    from allauth.account.models import EmailAddress

    return any(
        same_address(record.email, address)
        for record in EmailAddress.objects.filter(
            user=user, email__iexact=address.strip(), verified=True
        )
    )


def verify_address(user: User, address: str) -> None:
    """Mark the account's address verified, adding its record if it has none."""
    from allauth.account.models import EmailAddress

    record = EmailAddress.objects.filter(user=user, email__iexact=address).first()
    if record is None:
        has_primary = EmailAddress.objects.filter(user=user, primary=True).exists()
        EmailAddress.objects.create(
            user=user, email=user.email, primary=not has_primary, verified=True
        )
    elif not record.verified:
        record.verified = True
        record.save(update_fields=["verified"])


@transaction.atomic
def create_account_for_invitation(raw: str, *, password: str) -> User:
    """Create the account of an invited address, then accept the invitation.

    The invitation is the way in when sign-up is closed. Only a link that went
    to the address by email can create the account, and that is what verifies
    the address. A link the owner handed over (the instance sends no email)
    proves nothing about the address and never creates an account: it could
    otherwise be used to take the address or to learn whether an account uses
    it (docs/adr/0020).
    """
    invitation = find_invitation(raw)
    if invitation is None:
        raise Invitation.DoesNotExist
    if not invitation.delivered_by_email:
        raise PermissionDenied(_("This link cannot create an account."))
    if User.objects.filter(email__iexact=invitation.email).exists():
        raise ValidationError(_("An account already uses this address: sign in to accept."))
    with creation.creating(creation.HOME_INVITATION):
        user = User.objects.create_user(email=invitation.email, password=password)
    accept_invitation(user, raw)
    return user

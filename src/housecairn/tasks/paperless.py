"""Documents kept in Paperless-ngx, as papers of a piece of equipment or of the home
(docs/adr/0114).

Paperless pushes: a workflow of Paperless sends a webhook for each document it adds or
changes, with the number of the document, its title and the address of the sheet it belongs
to. HouseCairn keeps the number, never the file, and never calls Paperless: it holds no
token of it. The connection is off until a manager of the home turns it on.
"""

import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, models, transaction
from django.urls import Resolver404, resolve
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from housecairn.accounts.models import User
from housecairn.audit import services as audit
from housecairn.core.text import without_control_characters
from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.rooms.models import Item
from housecairn.tasks.models import (
    MAX_ATTACHMENTS_PER_TASK,
    PAPERLESS_TITLE_MAX_LENGTH,
    Attachment,
    PaperKind,
    PaperlessConnection,
    PaperlessDocument,
)

# The code of a document refused because the home does not receive them (the API says it).
PAPERLESS_OFF = "paperless_off"

AnyUser = User | AnonymousUser
# A target longer than this is not the address of a sheet.
TARGET_MAX_LENGTH = 2000
# Nor is a path of more parts than this: a prefix and a route of the application hold fewer.
_MAX_PARTS = 24


class PaperlessOffError(PermissionDenied):
    """A document sent to a home that does not receive documents from Paperless-ngx."""


def connection_of(home: Home) -> PaperlessConnection | None:
    return PaperlessConnection.objects.filter(home=home).first()


def is_on(home: Home) -> bool:
    connection = connection_of(home)
    return connection is not None and connection.enabled


def clean_url(raw: str) -> str:
    """The address of Paperless as kept: no query, no fragment, no slash at the end."""
    parts = urlsplit(raw.strip())
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))


@transaction.atomic
def set_connection(actor: AnyUser, home: Home, *, enabled: bool, url: str) -> PaperlessConnection:
    """Turn the connection on or off, and say where Paperless is: for a manager only.

    The address is needed to turn it on, since the papers link to it.
    """
    if not home_services.is_owner(actor, home):
        raise PermissionDenied
    home_services.check_not_archived(home)
    url = clean_url(url) if url else ""
    if enabled and not url:
        raise ValidationError({"url": _("Give the address of Paperless-ngx to turn it on.")})
    connection = PaperlessConnection.objects.select_for_update().filter(
        home=home
    ).first() or PaperlessConnection(home=home)
    was_on = connection.enabled
    connection.enabled = enabled
    connection.url = url
    connection.full_clean(exclude=["home"])
    connection.save()
    if was_on != enabled:
        audit.record(
            "paperless.turned_on" if enabled else "paperless.turned_off",
            actor=actor,
            home_id=home.pk,
        )
    return connection


def document_url(connection: PaperlessConnection | None, document: PaperlessDocument) -> str:
    """The page of the document in Paperless-ngx, or nothing when its address is not known."""
    if connection is None or not connection.url:
        return ""
    return f"{connection.url}/documents/{document.document}/details"


def documents_of(home: Home) -> models.QuerySet[PaperlessDocument]:
    """The Paperless papers of the home whose piece of equipment is still there."""
    return PaperlessDocument.objects.filter(home=home, item__deleted_at__isnull=True)


def clean_title(raw: str) -> str:
    """A title fit to show: no control or direction character, spaces folded."""
    return without_control_characters(" ".join((raw or "").split()))[:PAPERLESS_TITLE_MAX_LENGTH]


def clean_kind(raw: str) -> str:
    """One of the types of a paper, whatever its case; anything else is left unsaid.

    Lenient on purpose: a workflow that sends the type of document of Paperless ("Invoice",
    "Facture") must not have its documents refused for it.
    """
    value = (raw or "").strip().lower()
    return value if value in PaperKind.values else ""


@dataclass(frozen=True)
class Target:
    """Where a document goes: a piece of equipment, or the home itself (`item` None)."""

    item: Item | None


def _unknown() -> ValidationError:
    return ValidationError(
        {"target": _("Give the address of a piece of equipment of this home, or of the home.")}
    )


def target_of(home: Home, raw: str) -> Target:
    """The piece of equipment, or the home, that `raw` names.

    `raw` is the address of the sheet of a piece of equipment or of the home, as a browser
    shows it (whole, or its path only), or the id of either. Anything of another home, or
    that names nothing, is refused with the same message: it says nothing of what exists.
    """
    value = (raw or "").strip()
    if not value or len(value) > TARGET_MAX_LENGTH or without_control_characters(value) != value:
        raise _unknown()
    try:
        found = uuid.UUID(value)
    except ValueError:
        return _target_of_address(home, value)
    return _target_of_id(home, found)


def _target_of_id(home: Home, found: uuid.UUID) -> Target:
    if found == home.pk:
        return Target(None)
    item = Item.objects.filter(home=home, pk=found).first()
    if item is None:
        raise _unknown()
    return Target(item)


def _target_of_address(home: Home, value: str) -> Target:
    path = urlsplit(value).path
    parts = [part for part in path.split("/") if part]
    if len(parts) > _MAX_PARTS:
        raise _unknown()
    # Under a prefix (a proxy, the Ingress of Home Assistant) that the server receiving the
    # webhook does not see, the route starts further on: each start is tried, and the home
    # of the address must be this one.
    for start in range(len(parts)):
        try:
            match = resolve("/" + "/".join(parts[start:]) + "/")
        except Resolver404:
            continue
        if str(match.kwargs.get("home_id")) != str(home.pk):
            continue
        if match.view_name == "rooms:item-detail":
            return _target_of_id(home, match.kwargs["item_id"])
        if match.view_name == "homes:detail":
            return Target(None)
    raise _unknown()


@dataclass(frozen=True)
class Received:
    document: PaperlessDocument
    created: bool


def _room_for_one_more(home: Home, item: Item | None) -> None:
    files = Attachment.objects.filter(home=home, task=None, item=item).count()
    documents = PaperlessDocument.objects.filter(home=home, item=item).count()
    if files + documents >= MAX_ATTACHMENTS_PER_TASK:
        raise ValidationError(
            _("At most %(max)d papers for one task, one piece of equipment or the home."),
            params={"max": MAX_ATTACHMENTS_PER_TASK},
        )


def receive(
    actor: AnyUser, home: Home, *, document: int, target: str, title: str = "", kind: str = ""
) -> Received:
    """Keep the document `document` of Paperless as a paper of what `target` names.

    Sent again (Paperless sends a document each time it changes), it is the same paper: its
    title, type and place follow what was sent, and nothing is added. A member who may
    write, in a home that receives documents from Paperless.
    """
    home_services.check_not_archived(home)
    if not home_services.can_write(actor, home):
        raise PermissionDenied
    if not is_on(home):
        raise PaperlessOffError
    sent = PaperlessDocument(
        home=home,
        document=document,
        item=target_of(home, target).item,
        title=clean_title(title),
        kind=clean_kind(kind),
    )
    try:
        with transaction.atomic():
            return _keep(sent)
    except IntegrityError:
        # The same document sent twice at once: the other request made the paper first.
        with transaction.atomic():
            return _keep(sent)


def _keep(sent: PaperlessDocument) -> Received:
    """Save `sent`, or bring the paper of the same document of the home to what it says."""
    found = (
        PaperlessDocument.objects.select_for_update()
        .filter(home_id=sent.home_id, document=sent.document)
        .first()
    )
    if found is None:
        _room_for_one_more(sent.home, sent.item)
        sent.full_clean()
        sent.save()
        return Received(sent, True)
    changed = [
        name for name in ("item", "title", "kind") if getattr(found, name) != getattr(sent, name)
    ]
    if changed:
        if "item" in changed:
            _room_for_one_more(sent.home, sent.item)
        for name in changed:
            setattr(found, name, getattr(sent, name))
        found.full_clean()
        found.save()
    return Received(found, False)


def delete_document(actor: AnyUser, paper: PaperlessDocument) -> None:
    """Take the paper away; the document stays in Paperless, which HouseCairn never changes."""
    home_services.check_not_archived(paper.home)
    if not home_services.can_write(actor, paper.home):
        raise PermissionDenied
    paper.soft_delete()


def forget_documents_of_items(items: models.QuerySet[Item]) -> None:
    """The Paperless papers of equipment that goes go with it (`rooms.services`)."""
    PaperlessDocument.objects.filter(item__in=items).update(deleted_at=timezone.now())

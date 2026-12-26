"""What is to buy: the stock items that ran low, that tasks soon need, or that someone asked for.

The list is worked out on each reading, never stored: an item is on it when its quantity is
at or below its threshold, when the tasks due in the next days need more than there is, or
when `wanted_quantity` was set by hand. Only stock items can be on it, never free text, so
that what is noted is what a task later draws from the stock (docs/adr/0108).
"""

import datetime
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID, uuid5

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.translation import gettext as _

from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.rooms.models import Room
from housecairn.stock import services
from housecairn.stock.models import Article, Movement, MovementKind
from housecairn.stock.templatetags.stock_extras import amount

AnyUser = services.AnyUser

HORIZON_DAYS = 30
_ZERO = Decimal("0")
_ONE = Decimal("1")


@dataclass(frozen=True)
class Need:
    """A task due soon that lists the item."""

    task_id: UUID
    title: str
    due_on: datetime.date
    quantity: Decimal


@dataclass(frozen=True)
class Row:
    """An item to buy, with why and how much."""

    article: Article
    stock: Decimal
    low: bool
    wanted: Decimal | None
    needs: list[Need] = field(default_factory=list)
    missing: Decimal = _ZERO
    needed: Decimal = _ZERO

    @property
    def proposed(self) -> Decimal:
        """A quantity to start from: after it is bought and the tasks due soon took their share,
        the item is above its threshold (so it leaves the list), and what was asked is there."""
        threshold = self.article.threshold
        covering = self.needed - self.stock
        if threshold is not None:
            covering += threshold + _ONE
        parts = [_ONE, covering]
        if self.wanted is not None:
            parts.append(self.wanted)
        return max(parts)

    @property
    def rooms(self) -> list[Room]:
        """The rooms the article belongs to: listed on it, or holding an item it fits."""
        found = {room.pk: room for room in self.article.rooms.all()}
        for item in self.article.compatible_items.all():
            if getattr(item, "deleted_at", None) is None and item.room is not None:
                found.setdefault(item.room.pk, item.room)
        return sorted(found.values(), key=lambda room: room.name.casefold())

    @property
    def room_name(self) -> str:
        """The first room by name, for the line of the list; empty if none."""
        rooms = self.rooms
        return rooms[0].name if rooms else ""

    @property
    def rank(self) -> int:
        """Running low first, then what tasks need, then what was asked by hand."""
        return 0 if self.low else 1 if self.needs else 2


def _needs(home: Home, day: datetime.date, days: int) -> dict[UUID, list[Need]]:
    """Per article: the tasks due within `days` (or late) that list it, the soonest first."""
    from housecairn.tasks import materials
    from housecairn.tasks import services as task_services
    from housecairn.tasks.models import OPEN_STATUSES

    end = day + datetime.timedelta(days=days)
    soonest: dict[UUID, tuple[datetime.date, str]] = {}
    due = (
        task_services.occurrences_of(home)
        .filter(status__in=OPEN_STATUSES, due_on__isnull=False, due_on__lte=end)
        .order_by("due_on", "id")
        .values_list("task_id", "due_on", "task__title")
    )
    for task_id, due_on, title in due:
        if due_on is None:
            continue
        soonest.setdefault(task_id, (due_on, title))
    found: dict[UUID, list[Need]] = {}
    lines = materials.materials_of_home(home).filter(task_id__in=list(soonest))
    for line in lines:
        due_on, title = soonest[line.task_id]
        found.setdefault(line.article_id, []).append(
            Need(line.task_id, title, due_on, line.quantity)
        )
    for needs in found.values():
        needs.sort(key=lambda need: (need.due_on, need.title.casefold()))
    return found


def rows_of(home: Home, *, day: datetime.date | None = None, days: int = HORIZON_DAYS) -> list[Row]:
    """The items to buy in a home: running low, needed by a task soon, or asked by hand."""
    from housecairn.tasks import services as task_services

    day = day or task_services.today()
    needs = _needs(home, day, days)
    articles = (
        services.articles_of(home)
        .filter(
            models.Q(wanted_quantity__isnull=False)
            | models.Q(threshold__isnull=False, quantity__lte=models.F("threshold"))
            | models.Q(pk__in=list(needs))
        )
        .order_by("name", "created_at", "id")
        .prefetch_related("rooms", "compatible_items__room")
    )
    rows = []
    for article in articles:
        stock: Decimal = article.quantity  # type: ignore[attr-defined]
        wanted_by = needs.get(article.pk, [])
        missing = sum((need.quantity for need in wanted_by), _ZERO) - stock
        rows.append(
            Row(
                article=article,
                stock=stock,
                low=services.is_low(article, stock),
                wanted=article.wanted_quantity,
                needs=wanted_by if missing > _ZERO else [],
                missing=max(missing, _ZERO),
                needed=sum((need.quantity for need in wanted_by), _ZERO),
            )
        )
    kept = [row for row in rows if row.low or row.needs or row.wanted is not None]
    return sorted(kept, key=lambda row: (row.rank, row.article.name.casefold()))


def count(home: Home, *, day: datetime.date | None = None) -> int:
    """How many items are to buy: what the badge of Stock says."""
    return len(rows_of(home, day=day))


def _require_write(actor: AnyUser, home: Home) -> None:
    if not home_services.can_write(actor, home):
        raise PermissionDenied


def _check_quantity(quantity: Decimal) -> None:
    if quantity <= _ZERO:
        raise ValidationError({"quantity": _("The quantity must be more than zero.")})


@transaction.atomic
def want(actor: AnyUser, article: Article, quantity: Decimal) -> Article:
    """Put a stock item on the list by hand, with the quantity to buy."""
    _require_write(actor, article.home)
    _check_quantity(quantity)
    return services.update_article(actor, article, wanted_quantity=quantity)


@transaction.atomic
def want_by_name(actor: AnyUser, home: Home, name: str, quantity: Decimal) -> Article:
    """Put on the list the stock item of this name, created by its name alone if there is none."""
    _require_write(actor, home)
    _check_quantity(quantity)
    name = " ".join(name.split())
    if not name:
        raise ValidationError({"name": _("This field is required.")})
    # In Python: SQLite's case-insensitive match leaves accented letters alone.
    folded = name.casefold()
    article = next(
        (
            a
            for a in services.articles_of(home).order_by("created_at", "id")
            if a.name.casefold() == folded
        ),
        None,
    )
    if article is None:
        return services.create_article(
            actor,
            home,
            name=name,
            wanted_quantity=quantity,
        )
    return services.update_article(actor, article, wanted_quantity=quantity)


class AlreadyBoughtError(ValidationError):
    """The stock is not what the page showed: the same "Bought" was sent twice, or a page is old."""

    def __init__(self) -> None:
        super().__init__(_("Already added to stock."))


@transaction.atomic
def bought(actor: AnyUser, article: Article, quantity: Decimal, *, seen: Decimal) -> Movement:
    """Bring what was bought into the stock; the request by hand, if any, is cleared.

    `seen` is the stock the person saw when they tapped. Under the lock of the item, a stock
    that is not that one means the same "Bought" already went through (a double tap, a page
    left open): nothing is written.
    """
    _require_write(actor, article.home)
    _check_quantity(quantity)
    if services._lock_stock(article) != seen:
        raise AlreadyBoughtError
    return services.record_movement(
        actor,
        article,
        kind=MovementKind.ENTRY,
        quantity=quantity,
    )


def undo_id(movement: Movement) -> UUID:
    """The id of the exit that takes back this entry, so that a second undo writes nothing."""
    return uuid5(movement.pk, "to-buy-undo")


@transaction.atomic
def undo_bought(actor: AnyUser, movement: Movement, *, wanted: Decimal | None) -> bool:
    """Take back a "Bought" (an exit of the same quantity, never an erasure) and put back the
    request by hand it had settled. False when it was already taken back."""
    article = movement.article
    _require_write(actor, article.home)
    if movement.kind != MovementKind.ENTRY:
        raise PermissionDenied
    done = services.take_back_entry(actor, article, movement, movement_id=undo_id(movement))
    if done and wanted is not None and wanted > _ZERO:
        services.update_article(actor, article, wanted_quantity=wanted)
    return done


def as_text(rows: list[Row]) -> str:
    """The list as plain text to copy or share: one line per item, the quantity to buy."""
    return "\n".join(f"- {row.article.name}: {amount(row.article, row.proposed)}" for row in rows)

"""What is to buy: the stock items that ran low, that tasks soon need, or that someone asked for.

The list is worked out on each reading, never stored: an item is on it when its quantity is
at or below its threshold, when the tasks due in the next days need more than there is, or
when `wanted_quantity` was set by hand. Only stock items can be on it, never free text, so
that what is noted is what a task later draws from the stock (docs/adr/0104).
"""

import datetime
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.translation import gettext as _

from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.stock import services
from housecairn.stock.models import Article, MovementKind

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

    @property
    def proposed(self) -> Decimal:
        """A quantity to start from: what brings the item back above what is asked of it."""
        threshold = self.article.threshold
        parts = [_ONE]
        if self.low and threshold is not None:
            parts.append(threshold - self.stock)
        if self.missing > _ZERO:
            parts.append(self.missing)
        if self.wanted is not None:
            parts.append(self.wanted)
        return max(parts)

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
    article = services.articles_of(home).filter(name__iexact=name).first()
    if article is None:
        return services.create_article(
            actor,
            home,
            name=name,
            wanted_quantity=quantity,
        )
    return services.update_article(actor, article, wanted_quantity=quantity)


@transaction.atomic
def bought(actor: AnyUser, article: Article, quantity: Decimal) -> None:
    """Bring what was bought into the stock; the request by hand, if any, is cleared."""
    _require_write(actor, article.home)
    _check_quantity(quantity)
    services.record_movement(
        actor,
        article,
        kind=MovementKind.ENTRY,
        quantity=quantity,
    )

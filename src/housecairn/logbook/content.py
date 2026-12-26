"""What a logbook says, before it is set on paper (docs/adr/0112).

`build` reads one home and returns plain text in blocks; `pdf` sets them. Everything is read
through the querysets of the home, so nothing of another home can come in. What is personal
(names, contacts, amounts, serial and contract numbers, notes, the names of papers, photos,
the name of the home) is only read when the person asked for it.
"""

import datetime
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from django.db.models import Q, QuerySet
from django.utils.translation import gettext as _

from housecairn.accounts.names import person_name
from housecairn.core import dates
from housecairn.core.templatetags.money import money
from housecairn.core.text import without_control_characters
from housecairn.homes import diagnostics
from housecairn.homes.models import Home
from housecairn.homes.views import sheet_emergency, sheet_facts
from housecairn.logbook.usages import BLOCKS, DEADLINES, NOT_THE_CIL, Block, Damage, Usage
from housecairn.projects.models import Project
from housecairn.rooms import services as rooms
from housecairn.rooms.models import Item, Photo, Room
from housecairn.tasks import agenda
from housecairn.tasks import costs as task_costs
from housecairn.tasks import services as tasks
from housecairn.tasks.models import Attachment, PaperKind, Status

# Bounds of one logbook: the most recent rows of a block, the photos, the length of a text.
MAX_ROWS = 200
MAX_PHOTOS = 24
MAX_PHOTO_BYTES = 2 * 1024 * 1024
MAX_TEXT = 200
MAX_NOTE = 500
TEN_YEARS = 10
_BREAKS = re.compile(r"[\t\n\v\f\r\x85\u2028\u2029]")


def clean(value: object, limit: int = MAX_TEXT) -> str:
    """Text fit for one cell: no control character, one line of spaces, cut at `limit`."""
    # A line break or a tab is a space; any other control character goes. A no-break space (in
    # an amount, before a French colon) stays.
    text = without_control_characters(_BREAKS.sub(" ", str(value or "")))
    text = re.sub(" {2,}", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


@dataclass(frozen=True)
class Options:
    usage: str
    personal: bool = False
    year: int | None = None
    room: Room | None = None
    item: Item | None = None
    damage: str = Damage.WATER


@dataclass
class Section:
    """One block: facts (label and value), a table, paragraphs or photos, never empty."""

    block: str
    title: str
    facts: list[tuple[str, str]] = field(default_factory=list)
    headers: tuple[str, ...] = ()
    rows: list[tuple[str, ...]] = field(default_factory=list)
    more: int = 0
    paragraphs: list[str] = field(default_factory=list)
    photos: list[tuple[bytes, str]] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.facts or self.rows or self.paragraphs or self.photos)


@dataclass
class Logbook:
    title: str
    subtitle: str
    sections: list[Section]
    footer: list[str]


TITLES: dict[str, Callable[[Options], str]] = {
    Usage.SALE: lambda o: _("Logbook for the buyer"),
    Usage.INSURANCE: lambda o: _("Inventory for the insurer"),
    Usage.RENTAL: lambda o: _("Logbook for the tenant"),
    Usage.YEAR: lambda o: _("Year in review %(year)s") % {"year": o.year},
    Usage.EMERGENCY: lambda o: _("Emergency sheet"),
    Usage.CLAIM: lambda o: _("Claim file"),
}


class _Reader:
    """Reads the blocks of one logbook from one home."""

    def __init__(self, home: Home, options: Options, today: datetime.date) -> None:
        self.home = home
        self.options = options
        self.today = today
        self.personal = options.personal

    # ---------- helpers ----------

    def day(self, value: datetime.date | None) -> str:
        return dates.day(value) if value else ""

    def amount(self, value: Decimal | None) -> str:
        return money(value, self.home.currency) if value is not None else ""

    def year_bounds(self) -> tuple[datetime.date, datetime.date] | None:
        if self.options.usage != Usage.YEAR or self.options.year is None:
            return None
        return datetime.date(self.options.year, 1, 1), datetime.date(self.options.year, 12, 31)

    def target_items(self) -> list[Item] | None:
        """The items a claim is about; None: every running item of the home."""
        if self.options.usage != Usage.CLAIM:
            return None
        if self.options.item is not None:
            return [self.options.item]
        if self.options.room is not None:
            return list(
                rooms.items_of(self.home).filter(room=self.options.room, retired_on__isnull=True)
            )
        return None

    def items(self) -> list[Item]:
        chosen = self.target_items()
        if chosen is not None:
            return chosen
        return list(
            rooms.items_of(self.home)
            .filter(retired_on__isnull=True)
            .order_by("room__position", "room__name", "name", "id")
        )

    def table(self, section: Section, rows: Sequence[Sequence[object]], total: int) -> Section:
        section.rows = [tuple(clean(cell) for cell in row) for row in rows[:MAX_ROWS]]
        section.more = max(total - len(section.rows), 0)
        return section

    # ---------- blocks ----------

    def claim(self, section: Section) -> Section:
        damage = self.options.damage if self.options.damage in DEADLINES else Damage.OTHER
        section.facts = [(_("What happened"), str(Damage(damage).label))]
        section.paragraphs = [str(DEADLINES[damage])]
        return section

    def scope(self, section: Section) -> Section:
        if self.options.item is not None:
            section.facts = [
                (_("Equipment"), clean(self.options.item.name)),
                (_("Room"), clean(self.options.item.room.name)),
            ]
        elif self.options.room is not None:
            section.facts = [(_("Room"), clean(self.options.room.name))]
        else:
            section.facts = [(_("Room"), _("The whole home"))]
        return section

    def summary(self, section: Section) -> Section:
        bounds = self.year_bounds()
        if bounds is None:
            return section
        rows = agenda.history(self.home, agenda.HistoryFilter(after=bounds[0], before=bounds[1]))
        done = rows.filter(status=Status.DONE)
        facts = [
            (_("Tasks done"), str(done.count())),
            (_("Tasks skipped"), str(rows.filter(status=Status.SKIPPED).count())),
        ]
        if self.personal:
            cost = agenda.cost_of(done)
            if cost.with_cost:
                facts.append((_("Real cost"), self.amount(cost.total)))
        received = self.received().filter(received_on__range=bounds).count()
        if received:
            facts.append((_("Works received"), str(received)))
        section.facts = facts if done.exists() or received else []
        return section

    def description(self, section: Section) -> Section:
        section.facts = [(label, clean(value)) for label, value in sheet_facts(self.home)]
        return section

    def emergency(self, section: Section) -> Section:
        notes = Home._meta.get_field("emergency_notes").verbose_name
        section.facts = [
            (label, clean(value, MAX_NOTE))
            for label, value in sheet_emergency(self.home)
            if self.personal or label != notes
        ]
        return section

    def contacts(self, section: Section) -> Section:
        if not self.personal:
            return section
        found = tasks.contractors_of(self.home).order_by("name", "id")
        section.headers = (_("Name"), _("Trade"), _("Phone"), _("Email"))
        rows = [
            (
                c.name,
                c.trade_label,
                c.phone,
                c.email,
            )
            for c in found[:MAX_ROWS]
        ]
        return self.table(section, rows, found.count())

    def diagnostics(self, section: Section) -> Section:
        bounds = self.year_bounds()
        found = diagnostics.rows_of(self.home, self.today)
        if bounds is not None:
            found = [
                r
                for r in found
                if bounds[0] <= r["diagnostic"].done_on <= bounds[1]  # type: ignore[attr-defined]
            ]
        section.headers = (_("Type"), _("Made on"), _("Result"), _("Runs out on"))
        rows = []
        for row in found[:MAX_ROWS]:
            diagnostic = row["diagnostic"]
            name = diagnostic.title or diagnostic.get_kind_display()  # type: ignore[attr-defined]
            rows.append(
                (
                    name,
                    self.day(diagnostic.done_on),  # type: ignore[attr-defined]
                    diagnostic.result,  # type: ignore[attr-defined]
                    self.day(row["expires_on"]),  # type: ignore[arg-type]
                )
            )
        return self.table(section, rows, len(found))

    def received(self) -> QuerySet[Project]:
        return Project.objects.filter(home=self.home, received_on__isnull=False)

    def works(self, section: Section) -> Section:
        found = self.received().order_by("-received_on", "id")
        bounds = self.year_bounds()
        if bounds is not None:
            found = found.filter(received_on__range=bounds)
        section.headers = (
            _("Project"),
            _("Date of reception"),
            _("Ten-year warranty until"),
            _("Insurer of the contractor"),
        )
        rows = []
        for project in found[:MAX_ROWS]:
            received_on = project.received_on
            assert received_on is not None  # noqa: S101 - filtered above
            try:
                end = received_on.replace(year=received_on.year + TEN_YEARS)
            except ValueError:  # 29 February
                end = received_on.replace(year=received_on.year + TEN_YEARS, day=28)
            rows.append(
                (project.title, self.day(received_on), self.day(end), project.warranty_insurer)
            )
        return self.table(section, rows, found.count())

    def equipment(self, section: Section) -> Section:
        found = self.items()
        usage = self.options.usage
        priced = self.personal and usage in (Usage.INSURANCE, Usage.CLAIM)
        brief = usage == Usage.RENTAL
        headers = [_("Name"), _("Room"), _("Brand, model")]
        if not brief:
            headers += [_("Since"), _("Warranty until")]
        if priced:
            headers += [_("Serial number"), _("Price")]
        section.headers = tuple(headers)
        rows = []
        total = Decimal(0)
        for item in found[:MAX_ROWS]:
            brand = " · ".join(part for part in (item.brand, item.model) if part)
            row = [item.name, item.room.name, brand]
            if not brief:
                row += [
                    self.day(item.installed_on or item.purchased_on),
                    self.day(item.warranty_ends_on),
                ]
            if priced:
                row += [item.serial_number, self.amount(item.purchase_price)]
                total += item.purchase_price or 0
            rows.append(tuple(row))
        self.table(section, rows, len(found))
        if priced and total:
            section.paragraphs = [
                _("Total of the prices: %(total)s") % {"total": self.amount(total)}
            ]
        return section

    def history(self, section: Section) -> Section:
        selection = agenda.HistoryFilter(status="done")
        bounds = self.year_bounds()
        if bounds is not None:
            selection = agenda.HistoryFilter(status="done", after=bounds[0], before=bounds[1])
        claim = self.options.usage == Usage.CLAIM
        if claim and self.options.item is not None:
            selection = agenda.HistoryFilter(status="done", item=self.options.item.id)
        found = agenda.history(self.home, selection)
        if claim and self.options.item is None and self.options.room is not None:
            # The tasks of the room and of its items, and nothing else: an empty `items` in
            # HistoryFilter means "no filter", so a room without items would list the home.
            room = self.options.room
            found = found.filter(Q(task__room=room) | Q(task__item__room=room))
        shown = list(found[:MAX_ROWS])
        if self.personal:
            shown = task_costs.attach(shown)
        headers = [_("Done on"), _("Task"), _("Where")]
        if self.personal:
            headers += [_("By"), _("Cost")]
        section.headers = tuple(headers)
        rows = []
        for occurrence in shown:
            task = occurrence.task
            where = task.item.name if task.item else (task.room.name if task.room else "")
            closed_on = occurrence.closed_on  # type: ignore[attr-defined]
            row: list[object] = [self.day(closed_on), task.title, where]
            if self.personal:
                who = task.contractor.name if task.contractor else ""
                row += [
                    who or person_name(occurrence.completed_by),
                    self.amount(occurrence.cost.total),  # type: ignore[attr-defined]
                ]
            rows.append(tuple(row))
        return self.table(section, rows, found.count())

    def papers(self, section: Section) -> Section:
        usage = self.options.usage
        chosen = self.target_items()
        found = Attachment.objects.filter(home=self.home, task__isnull=True).select_related("item")
        if chosen is not None:
            found = found.filter(item__in=chosen)
        else:
            found = found.filter(
                Q(item__isnull=True)
                | Q(item__retired_on__isnull=True, item__deleted_at__isnull=True)
            )
        if usage == Usage.RENTAL:
            found = found.filter(kind=PaperKind.MANUAL, item__isnull=False)
        elif usage == Usage.INSURANCE:
            found = found.filter(kind__in=(PaperKind.INVOICE, PaperKind.WARRANTY, PaperKind.PROOF))
        found = found.order_by("item__name", "created_at", "id")
        headers = [_("Type"), _("For")]
        if self.personal:
            headers.append(_("Name"))
        headers.append(_("Added on"))
        section.headers = tuple(headers)
        rows = []
        for paper in found[:MAX_ROWS]:
            row: list[object] = [
                paper.get_kind_display() if paper.kind else _("Paper"),
                paper.item.name if paper.item else _("The home"),
            ]
            if self.personal:
                row.append(paper.name)
            row.append(self.day(paper.created_at.date()))
            rows.append(tuple(row))
        return self.table(section, rows, found.count())

    def photos(self, section: Section) -> Section:
        if not self.personal:
            return section
        chosen = self.target_items()
        found = Photo.objects.filter(home=self.home).exclude(thumbnail="")
        if self.options.usage == Usage.CLAIM and self.options.room is not None:
            found = found.filter(Q(room=self.options.room) | Q(item__in=chosen or []))
        elif chosen is not None:
            found = found.filter(item__in=chosen)
        else:
            found = found.filter(
                item__isnull=False, item__retired_on__isnull=True, item__deleted_at__isnull=True
            )
        found = found.select_related("item", "room").order_by("created_at", "id")
        for photo in found[: MAX_PHOTOS * 2]:
            if len(section.photos) >= MAX_PHOTOS:
                break
            data = _read(photo)
            if data is None:
                continue
            where = photo.item.name if photo.item_id else (photo.room.name if photo.room_id else "")
            caption = " · ".join(part for part in (clean(where), clean(photo.caption)) if part)
            section.photos.append((data, caption))
        section.more = max(found.count() - len(section.photos), 0) if section.photos else 0
        return section


def _read(photo: Photo) -> bytes | None:
    """The thumbnail the application made of a photo; None when it is missing or too big."""
    try:
        if photo.thumbnail.size > MAX_PHOTO_BYTES:
            return None
        with photo.thumbnail.open("rb") as handle:
            data: bytes = handle.read(MAX_PHOTO_BYTES + 1)
    except (OSError, ValueError):
        return None
    return data if len(data) <= MAX_PHOTO_BYTES else None


def first_year(home: Home) -> int:
    """The first year the home has something done in it, or the year it was added."""
    oldest = (
        tasks.occurrences_of(home)
        .filter(status=Status.DONE, completed_on__isnull=False)
        .order_by("completed_on")
        .values_list("completed_on", flat=True)
        .first()
    )
    added = home.created_at.year
    return min(oldest.year, added) if oldest else added


def build(home: Home, options: Options, today: datetime.date) -> Logbook:
    """The text of the logbook of `home` for `options`, block by block, without empty ones."""
    reader = _Reader(home, options, today)
    sections = []
    for block in BLOCKS[options.usage]:
        section = Section(block=block, title=str(Block(block).label))
        getattr(reader, block)(section)
        if not section.empty:
            sections.append(section)
    footer = [_("Made with HouseCairn on %(day)s.") % {"day": dates.day(today)}]
    if options.usage in NOT_THE_CIL:
        footer.append(
            _(
                "In France, this logbook does not replace the carnet d'information du "
                "logement (CIL)."
            )
        )
    if not options.personal:
        footer.append(_("Names, contacts, amounts, notes and photos are left out."))
    return Logbook(
        title=TITLES[options.usage](options),
        subtitle=clean(home.name) if options.personal else "",
        sections=sections,
        footer=footer,
    )

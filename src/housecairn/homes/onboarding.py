"""The first use of a home, in three steps: its name, its rooms, its equipment (docs/adr/0103).

Each step is a plain form, works without JavaScript and may be skipped or sent again: what it
would create twice is found and left alone, so a double send and a return to a step add
nothing. The last step turns each piece of equipment into an item of the right room and its
usual upkeep tasks, dated: the first dates are spread over the next eight weeks, so that the
plan starts with nothing overdue and not everything on the same day.
"""

import datetime
from dataclasses import dataclass, field
from typing import Any

from babel.numbers import get_territory_currencies
from django.db import transaction
from django.db.models import Q
from django.http import HttpRequest
from django.utils import translation
from django.utils.translation import gettext as _

from housecairn.homes.models import Hemisphere, Home
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item, ItemKind, Room, RoomKind
from housecairn.tasks import recurrence, task_templates
from housecairn.tasks import services as task_services
from housecairn.tasks.models import RepeatUnit, Task

# The rooms offered by the second step, in the order of the screen. Bedrooms are counted
# apart, since a home often has several.
ROOM_KINDS: tuple[str, ...] = (
    RoomKind.KITCHEN,
    RoomKind.LIVING,
    RoomKind.BATHROOM,
    RoomKind.HALLWAY,
    RoomKind.UTILITY,
    RoomKind.OFFICE,
    RoomKind.GARAGE,
    RoomKind.CELLAR,
    RoomKind.ATTIC,
    RoomKind.OUTDOOR,
)
# Ticked when a home has no room yet: what almost every home has.
SUGGESTED_KINDS: tuple[str, ...] = (RoomKind.KITCHEN, RoomKind.LIVING, RoomKind.BATHROOM)
MAX_BEDROOMS = 9

# The first dates of the plan: from FIRST_DAY days after today to SPREAD_DAYS days after it.
FIRST_DAY = 2
SPREAD_DAYS = 56
# A task that comes back less often than this is left without a date: its first time depends
# on the age of the equipment (a smoke alarm is replaced ten years after it was made), which
# the person knows and the plan does not.
LONGEST_DATED = datetime.timedelta(days=366)

# Territories of the southern hemisphere, for the default of the seasons (docs/adr/0045).
SOUTH = frozenset(
    {
        "AR", "AU", "BO", "BR", "BW", "CL", "FJ", "LS", "MG", "MU", "MW", "MZ", "NA", "NC",
        "NZ", "PE", "PF", "PY", "RE", "SZ", "UY", "YT", "ZA", "ZM", "ZW",
    }
)  # fmt: skip


def _territories(request: HttpRequest) -> list[str]:
    """The regions of the languages the browser asks for, in its order (`fr-CA` gives CA)."""
    header = request.META.get("HTTP_ACCEPT_LANGUAGE", "")
    found = []
    for part in header.split(","):
        tag = part.split(";")[0].strip().replace("_", "-")
        pieces = tag.split("-")
        if len(pieces) >= 2 and len(pieces[-1]) == 2 and pieces[-1].isalpha():
            found.append(pieces[-1].upper())
    return found


def defaults_for(request: HttpRequest) -> dict[str, str]:
    """The currency and hemisphere of a new home, from the region the browser names.

    Without a region, the defaults of a home: the euro and the north. The person sees both
    in the first step and changes them there or later.
    """
    for territory in _territories(request):
        # An unknown region, or one without a currency of its own, has none: try the next.
        currencies = get_territory_currencies(territory, tender=True)
        if currencies:
            hemisphere = Hemisphere.SOUTH if territory in SOUTH else Hemisphere.NORTH
            return {"currency": currencies[0], "hemisphere": str(hemisphere)}
    return {"currency": "EUR", "hemisphere": str(Hemisphere.NORTH)}


# ---------- step 2: rooms ----------


def bedroom_count(home: Home) -> int:
    return Room.objects.filter(home=home, kind=RoomKind.BEDROOM).count()


def kinds_of(home: Home) -> set[str]:
    return set(Room.objects.filter(home=home).values_list("kind", flat=True))


@transaction.atomic
def add_rooms(actor: Any, home: Home, kinds: list[str], bedrooms: int) -> list[Room]:
    """The rooms of `kinds` the home lacks, and bedrooms up to `bedrooms`; never one twice.

    A kind the home already has is left as it is, and nothing is removed: a step sent twice,
    or sent again later with fewer rooms, adds nothing.
    """
    Home.objects.select_for_update().filter(pk=home.pk).first()
    present = kinds_of(home)
    made = [
        room_services.create_room(actor, home, kind=kind)
        for kind in ROOM_KINDS
        if kind in kinds and kind not in present
    ]
    have = bedroom_count(home)
    wanted = max(0, min(bedrooms, MAX_BEDROOMS))
    for number in range(have + 1, wanted + 1):
        name = _("Bedroom %(number)s") % {"number": number} if wanted > 1 else ""
        made.append(room_services.create_room(actor, home, kind=RoomKind.BEDROOM, name=name))
    return made


# ---------- step 3: equipment ----------


@dataclass(frozen=True)
class Plan:
    """What the last step made: the tasks, the first one dated, and how many have no date."""

    tasks: list[Task] = field(default_factory=list)
    first: Task | None = None
    first_on: datetime.date | None = None
    undated: int = 0


def _preferred_kinds(templates: list[task_templates.Template]) -> list[str]:
    kinds: list[str] = []
    for template in templates:
        kinds += [kind for kind in template.room_kinds if kind not in kinds]
    return kinds


def room_for(home: Home, equipment_id: str) -> Room | None:
    """The room an equipment goes in: the first of the kinds its templates name, else the
    first room of the home; None when the home has no room."""
    rooms = list(Room.objects.filter(home=home))
    by_kind: dict[str, Room] = {}
    for room in rooms:
        by_kind.setdefault(room.kind, room)
    for kind in _preferred_kinds(task_templates.library().of_equipment(equipment_id)):
        if kind in by_kind:
            return by_kind[kind]
    return rooms[0] if rooms else None


def is_added(home: Home, equipment_id: str) -> bool:
    """Whether the home already has this equipment: its item, or one of its tasks.

    Found by its name or titles in any language of the library: what was made in French is
    still found when the page is sent again in English, and nothing is made twice.
    """
    library = task_templates.library()
    equipment = next(e for e in library.equipment if e.id == equipment_id)
    named = Q(name__iexact=equipment.name.en) | Q(name__iexact=equipment.name.fr)
    titles = {
        title for t in library.of_equipment(equipment_id) for title in (t.title.en, t.title.fr)
    }
    return (
        Item.objects.filter(named, home=home).exists()
        or Task.objects.filter(home=home, title__in=titles).exists()
    )


def _every(template: task_templates.Template) -> datetime.timedelta:
    days = {RepeatUnit.DAY: 1, RepeatUnit.WEEK: 7, RepeatUnit.MONTH: 30, RepeatUnit.YEAR: 365}
    return datetime.timedelta(days=days.get(RepeatUnit(template.unit), 365) * template.interval)


def _in_season(template: task_templates.Template, home: Home, day: datetime.date) -> datetime.date:
    """`day`, or the first day of the season of the template when `day` is out of it."""
    window = recurrence.season_window(template.season, home.hemisphere)
    if window is None:
        return day
    rule = recurrence.Rule(season_start=window[0], season_end=window[1])
    if recurrence.in_season(rule, day):
        return day
    year = day.year if day.month < window[0] else day.year + 1
    return datetime.date(year, window[0], 1)


def first_dates(
    templates: list[task_templates.Template], home: Home, day: datetime.date
) -> list[datetime.date | None]:
    """The first date of each template, in their order: the most frequent first, spread.

    The dated ones take evenly spaced days from FIRST_DAY to SPREAD_DAYS after `day`, the most
    frequent first; a seasonal one moves to the start of its season when its day is out of it.
    """
    dated = sorted(
        (i for i, t in enumerate(templates) if _every(t) <= LONGEST_DATED),
        key=lambda i: (_every(templates[i]), i),
    )
    dates: list[datetime.date | None] = [None] * len(templates)
    span = SPREAD_DAYS - FIRST_DAY
    for rank, index in enumerate(dated):
        offset = FIRST_DAY + (span * rank // (len(dated) - 1) if len(dated) > 1 else 0)
        dates[index] = _in_season(templates[index], home, day + datetime.timedelta(days=offset))
    return dates


@transaction.atomic
def add_equipment(
    actor: Any,
    home: Home,
    equipment_ids: list[str],
    *,
    day: datetime.date | None = None,
    language: str | None = None,
) -> Plan:
    """For each piece of equipment the home lacks: its item in its room, and its dated tasks.

    ValueError for an unknown identifier. Equipment the home already has (`is_added`) is left
    alone, so a double send adds nothing; the lock on the home makes two sends wait for each
    other.
    """
    language = language or translation.get_language()
    library = task_templates.library()
    known = {e.id: e for e in library.equipment}
    unknown = [e for e in equipment_ids if e not in known]
    if unknown:
        raise ValueError(unknown[0])
    Home.objects.select_for_update().filter(pk=home.pk).first()
    day = day or task_services.today()
    chosen = [e for e in known if e in equipment_ids and not is_added(home, e)]
    pairs: list[tuple[task_templates.Template, Item | None, Room | None]] = []
    for equipment_id in chosen:
        templates = library.of_equipment(equipment_id)
        room = room_for(home, equipment_id)
        item = None
        if room is not None:
            kind = templates[0].item_kind if templates else ItemKind.EQUIPMENT
            item = room_services.create_item(
                actor, room, name=known[equipment_id].name.get(language), kind=kind
            )
        pairs += [(template, item, room) for template in templates]
    dates = first_dates([template for template, _item, _room in pairs], home, day)
    tasks = [
        task_services.create_task(
            actor, home, due_on=due_on, room=room, item=item, **template.task_fields(language)
        )
        for (template, item, room), due_on in zip(pairs, dates, strict=True)
    ]
    dated = sorted(
        ((due_on, i) for i, due_on in enumerate(dates) if due_on is not None),
    )
    first = tasks[dated[0][1]] if dated else None
    return Plan(
        tasks=tasks,
        first=first,
        first_on=dated[0][0] if dated else None,
        undated=sum(1 for due_on in dates if due_on is None),
    )

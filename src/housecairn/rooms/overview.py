"""The state of each room for the Home screen: late, soon, or up to date, and what comes next.

Read only. Open tasks come from `tasks.services`; the items that are retired do not count
(docs/adr/0107), nor does a task that is hidden until a later day.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from housecairn.homes.models import Home
from housecairn.tasks import services as tasks_services
from housecairn.tasks.models import Occurrence

SOON_DAYS = 7  # a task due within this many days makes its room "soon"

LATE = "late"
SOON = "soon"
OK = "ok"


@dataclass(frozen=True)
class RoomState:
    """One room: the state of its open tasks and the next one with a date."""

    state: str = ""  # "" when the room has no open task with a date
    late: int = 0
    next: Occurrence | None = None


@dataclass(frozen=True)
class Overview:
    """What the Home screen says: the states by room and the arrears of the whole home."""

    rooms: dict[UUID, RoomState]
    late: int


def _counted(home: Home, day: datetime.date) -> Any:
    return (
        tasks_services.open_occurrences(home, day=day)
        .filter(due_on__isnull=False)
        .exclude(task__item__retired_on__isnull=False)
        .order_by("due_on", "task__title", "id")
    )


def overview(home: Home, *, day: datetime.date | None = None) -> Overview:
    day = day or tasks_services.today()
    soon_until = day + datetime.timedelta(days=SOON_DAYS)
    first: dict[UUID, Occurrence] = {}
    late: dict[UUID, int] = {}
    late_total = 0
    for occurrence in _counted(home, day):
        is_late = (occurrence.due_on or day) < day
        late_total += is_late
        room_id = occurrence.task.room_id
        if room_id is None:
            continue
        first.setdefault(room_id, occurrence)
        if is_late:
            late[room_id] = late.get(room_id, 0) + 1
    rooms: dict[UUID, RoomState] = {}
    for room_id, occurrence in first.items():
        due = occurrence.due_on or day  # every row counted has a date
        state = LATE if due < day else SOON if due <= soon_until else OK
        rooms[room_id] = RoomState(state=state, late=late.get(room_id, 0), next=occurrence)
    return Overview(rooms=rooms, late=late_total)

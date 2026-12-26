import datetime
from decimal import Decimal
from typing import Any

from django import template
from django.db.models import F
from django.utils.dates import MONTHS
from django.utils.safestring import SafeString
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from housecairn.accounts.names import person_name
from housecairn.core import navigation
from housecairn.rooms.models import Item, Room
from housecairn.tasks import durations, in_place, markup, paperless, recurrence, usage
from housecairn.tasks.models import (
    OPEN_STATUSES,
    Attachment,
    Occurrence,
    RepeatMode,
    Season,
    Task,
)

register = template.Library()


@register.simple_tag
def item_papers(item: Item) -> list[Attachment]:
    """The papers kept with a piece of equipment (docs/adr/0106), oldest first."""
    return list(Attachment.objects.filter(home_id=item.home_id, item=item)[:50])


@register.simple_tag
def home_papers(home: Any) -> list[Attachment]:
    """The papers of the home itself, neither of a task nor of a piece of equipment (ADR 0106)."""
    return list(Attachment.objects.filter(home=home, task__isnull=True, item__isnull=True)[:50])


@register.simple_tag
def paperless_papers(home: Any, item: Item | None = None) -> list[tuple[Any, str]]:
    """The documents of Paperless-ngx kept as papers of `item`, or of the home itself, each
    with the link of its page in Paperless (docs/adr/0114)."""
    rows = paperless.documents_of(home).filter(item=item)[:50]
    connection = paperless.connection_of(home) if rows else None
    return [(row, paperless.document_url(connection, row)) for row in rows]


@register.filter
def with_next(url: str, next_url: str | None) -> str:
    """`url` with `next=<next_url>`, cleaned as every `next` (core.navigation).

    For the row of an occurrence, which knows the page it is on even when it comes back
    alone, in the answer to an action in place.
    """
    return navigation.with_next(url, navigation.clean_next(next_url or ""))


@register.inclusion_tag("tasks/_undo.html", takes_context=True)
def undo_banner(context: template.Context) -> dict[str, Any]:
    """The banner kept for this page by an action without script, read once (NAV-12)."""
    request = context.get("request")
    kept = in_place.take(request) if request is not None else None
    return {"request": request, "csrf_token": context.get("csrf_token"), **(kept or {})}


@register.filter
def markdown(value: str) -> SafeString:
    """The procedure of a task as safe HTML (docs/adr/0031)."""
    return markup.render(value)


@register.filter
def duration(minutes: int | None) -> str:
    """An estimated duration in minutes as people say it ("1 h 30", "2 days")."""
    return durations.label(minutes) if minutes else ""


@register.filter
def late_days(occurrence: Occurrence, today: datetime.date) -> int:
    """How many days an open occurrence is past its date; 0 if it is not."""
    if not occurrence.is_open or occurrence.due_on is None or occurrence.due_on >= today:
        return 0
    return (today - occurrence.due_on).days


@register.filter
def repeats(task: Task) -> dict[str, Any] | None:
    """The unit and the interval of a repeated task, for the words of its pill; None if once."""
    if task.repeat_mode == RepeatMode.ONCE or not task.repeat_interval:
        return None
    if task.repeat_unit not in recurrence.UNITS:
        return None
    return {"unit": task.repeat_unit, "interval": task.repeat_interval}


@register.filter
def days_until(occurrence: Occurrence, today: datetime.date) -> int | None:
    if occurrence.due_on is None:
        return None
    return (occurrence.due_on - today).days


@register.filter
def repeat_summary(task: Task, short: str = "") -> str:
    """The rule of a task in a sentence, in the language of the interface.

    `short` (the pill at the top of the page) leaves the use out of a rule of the calendar:
    the pill **By use** says it, and the block *When* gives the whole sentence.
    """
    n = task.repeat_interval
    unit = task.repeat_unit
    threshold = task.usage_threshold
    if task.repeat_mode == RepeatMode.ONCE:
        if threshold is not None:
            return usage.rule_text(threshold, task.usage_unit, with_calendar=False)
        return _("Once")
    if task.repeat_mode == RepeatMode.FIXED:
        text = {
            "day": ngettext("Every day", "Every %(n)d days", n),
            "week": ngettext("Every week", "Every %(n)d weeks", n),
            "month": ngettext("Every month", "Every %(n)d months", n),
            "year": ngettext("Every year", "Every %(n)d years", n),
        }[unit] % {"n": n}
    else:
        text = {
            "day": ngettext("A day after the last time", "%(n)d days after the last time", n),
            "week": ngettext("A week after the last time", "%(n)d weeks after the last time", n),
            "month": ngettext("A month after the last time", "%(n)d months after the last time", n),
            "year": ngettext("A year after the last time", "%(n)d years after the last time", n),
        }[unit] % {"n": n}
    if task.season_start_month and task.season_end_month:
        if task.season and task.season != Season.CUSTOM:
            text += ", " + str(Season(task.season).label)
        text += ", " + _("from %(start)s to %(end)s") % {
            "start": MONTHS[task.season_start_month],
            "end": MONTHS[task.season_end_month],
        }
    if threshold is not None and not short:
        text += ". " + usage.rule_text(threshold, task.usage_unit, with_calendar=True)
    return text


@register.simple_tag
def use_of(task: Task, occurrence: Occurrence | None) -> usage.Progress | None:
    """Where a task by use stands, for its page; None for a task that does not count use."""
    return usage.progress(task, occurrence)


@register.filter
def use_amount(value: Decimal, unit: str) -> str:
    """A quantity of use with its unit: "500 hours"."""
    return usage.amount(value, unit)


@register.simple_tag
def open_occurrences_for(target: Room | Item) -> list[Occurrence]:
    """The open occurrences of the tasks of a room or of an item, oldest date first.

    For the sheets of rooms and items, which only read them (docs/adr/0031).
    """
    field = "task__room" if isinstance(target, Room) else "task__item"
    rows = Occurrence.objects.filter(
        home_id=target.home_id,
        task__deleted_at__isnull=True,
        status__in=OPEN_STATUSES,
        **{field: target},
    ).select_related("task__room", "task__item", "task__assignee")
    return list(rows.order_by(F("due_on").asc(nulls_last=True), "created_at", "id")[:20])


@register.filter
def where_and_who(occurrence: Occurrence) -> str:
    """Where a closed occurrence happened and who was involved, in one line for History."""
    task = occurrence.task
    parts = [
        task.room.name if task.room else "",
        task.item.name if task.item else "",
        task.contractor.name if task.contractor else "",
        person_name(occurrence.completed_by),
    ]
    return " · ".join(part for part in parts if part)

"""Tasks that come back by use: the readings of their counter (docs/adr/0113).

A task by use has a threshold ("500 hours") and a unit. Its counter is read by a person (the
task page, the sheet of a time done) or sent by an application (Home Assistant, through
`POST /api/v1/homes/<id>/readings/`). The counter only goes up, or starts again from zero
when the device resets it: each reading adds to the use of the open time what the counter
went up by since the last reading, or its whole value after a reset. The use of a time
reaching the threshold makes it due on that day; a rule of the calendar, when the task has
one as well, keeps its own date, so the first of the two wins.

The work of a reading is bounded: it reads and writes the task, its open time and one row,
whatever the number of readings before it. Nothing is cut short in silence: a value, a date
or a count out of range is refused with what to do.
"""

import datetime
from dataclasses import dataclass
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from housecairn.accounts.models import User
from housecairn.core.text import without_control_characters
from housecairn.homes import services as home_services
from housecairn.sync import rows as changelog
from housecairn.tasks.models import (
    OPEN_STATUSES,
    READING_KEY_MAX_LENGTH,
    USAGE_COUNT_MAX,
    USAGE_MAX,
    Occurrence,
    ReadingSource,
    Status,
    Task,
    UsageReading,
)

AnyUser = User | AnonymousUser

# A clock a little ahead is not a reading from the future: the margin it is given.
FUTURE_MARGIN = datetime.timedelta(minutes=5)
# The readings a task keeps, the most recent: the use is counted as they come, so the older
# ones are a record only, and an application that sends one a minute does not fill the disk.
KEPT_READINGS = 1000


@dataclass(frozen=True)
class Recorded:
    """A reading and whether it is new: False when the same one had already come."""

    reading: UsageReading
    created: bool


@dataclass(frozen=True)
class Progress:
    """Where a task by use stands: the use of its open time against its threshold."""

    used: Decimal
    threshold: Decimal
    unit: str
    last: Decimal | None
    last_at: datetime.datetime | None

    @property
    def reached(self) -> bool:
        return self.used >= self.threshold

    @property
    def left(self) -> Decimal:
        return max(self.threshold - self.used, Decimal(0))


def progress(task: Task, occurrence: Occurrence | None) -> Progress | None:
    """The use of the open time of a task by use; None for a task that does not count use."""
    if task.usage_threshold is None:
        return None
    used = occurrence.usage_used if occurrence is not None else Decimal(0)
    return Progress(
        used, task.usage_threshold, task.usage_unit, task.usage_last, task.usage_last_at
    )


def clean_key(key: str) -> str:
    """The key of a reading as it is kept: one line, without control characters."""
    cleaned = " ".join(without_control_characters(key or "").split())
    if key and not cleaned:
        # A key that cleans down to nothing would make a retry count twice.
        raise ValidationError({"key": _("Give a key with at least one visible character.")})
    if len(cleaned) > READING_KEY_MAX_LENGTH:
        raise ValidationError(
            {"key": _("At most %(max)d characters.") % {"max": READING_KEY_MAX_LENGTH}}
        )
    return cleaned


def _check_value(value: Decimal) -> None:
    if not value.is_finite() or value < 0 or value > USAGE_MAX:
        raise ValidationError(
            {
                "value": _("Give the counter as a number from 0 to %(max)s.")
                % {"max": f"{USAGE_MAX:.0f}"}
            }
        )


def _check_taken_at(task: Task, taken_at: datetime.datetime, now: datetime.datetime) -> None:
    from housecairn.tasks.services import date_bounds

    if taken_at > now + FUTURE_MARGIN:
        raise ValidationError({"taken_at": _("The reading cannot be in the future.")})
    low, _high = date_bounds()
    if taken_at.date() < low:
        raise ValidationError({"taken_at": _("This date is too far in the past.")})
    if task.usage_last_at is not None and taken_at < task.usage_last_at:
        raise ValidationError(
            {
                "taken_at": _(
                    "A later reading is already there: send the readings in the order "
                    "they were taken."
                )
            }
        )


def _counted(last: Decimal | None, value: Decimal) -> Decimal:
    """What a reading adds: the rise since the last one, or all of it after a reset."""
    if last is None:
        return Decimal(0)  # the first reading is where the count starts
    return value - last if value >= last else value


def _add_use(task: Task, occurrence: Occurrence, counted: Decimal) -> None:
    """Count `counted` on a time; reaching the threshold while it is open makes it due today."""
    from housecairn.tasks import services

    before = occurrence.usage_used
    after = before + counted
    if after > USAGE_COUNT_MAX:
        raise ValidationError(
            {"value": _("This time of the task has counted as much use as it can: mark it done.")}
        )
    occurrence.usage_used = after
    fields = ["usage_used", "updated_at"]
    threshold = task.usage_threshold
    if occurrence.is_open and threshold is not None and before < threshold <= after:
        fields += _due_today(task, occurrence, services.today())
    changelog.save(occurrence, update_fields=fields)


def _due_today(task: Task, occurrence: Occurrence, day: datetime.date) -> list[str]:
    """Make an open time due on `day`, unless it already is by then; the fields written."""
    from housecairn.tasks import services

    if occurrence.due_on is not None and occurrence.due_on <= day:
        return []
    occurrence.due_on = day
    occurrence.visible_from = services.visible_from_of(task, day)
    occurrence.status = Status.PLANNED
    occurrence.postponed_from = None
    return ["due_on", "visible_from", "status", "postponed_from"]


def _prune(task: Task) -> None:
    """Keep the `KEPT_READINGS` latest readings of a task; the use they counted stays."""
    stale = list(
        UsageReading.all_objects.filter(task=task)
        .order_by("-taken_at", "-created_at", "-id")
        .values_list("pk", flat=True)[KEPT_READINGS : KEPT_READINGS + 100]
    )
    if stale:
        UsageReading.all_objects.filter(pk__in=stale).delete()


@transaction.atomic
def record_reading(
    actor: AnyUser,
    task: Task,
    *,
    value: Decimal,
    taken_at: datetime.datetime | None = None,
    key: str = "",
    source: str = ReadingSource.WEB,
    closing: Occurrence | None = None,
) -> Recorded:
    """Keep a value read on the counter of a task by use, and count the use it adds.

    `closing` is a time just done whose reading is given afterwards (the sheet of a time
    done): the value is the counter when it was done, counted on that time, and the next
    time starts from it. Otherwise the reading counts on the open time.

    Sent twice, a reading is kept once: the same `key`, or the same value at the same
    instant as the last reading, gives back the reading already there (`created` False).
    """
    if not home_services.can_write(actor, task.home):
        raise PermissionDenied
    locked: Task = Task.objects.select_for_update().select_related("home").get(pk=task.pk)
    if not locked.counts_use:
        raise ValidationError(_("This task does not come back by use."))
    _check_value(value)
    key = clean_key(key)
    now = timezone.now()
    taken_at = taken_at or now
    if timezone.is_naive(taken_at):
        raise ValidationError({"taken_at": _("Give the time zone of the reading.")})
    if key:
        known = UsageReading.objects.filter(task=locked, key=key).first()
        if known is not None:
            if known.value != value:
                raise ValidationError({"key": _("This key was already sent with another value.")})
            return Recorded(known, False)
    last = (
        UsageReading.objects.filter(task=locked).order_by("-taken_at", "-created_at", "-id").first()
    )
    if (
        last is not None
        and last.taken_at == taken_at
        and last.value == value
        and locked.usage_last_at == taken_at
    ):
        return Recorded(last, False)
    _check_taken_at(locked, taken_at, now)
    target = _target(locked, closing)
    counted = _counted(locked.usage_last, value)
    if target is not None:
        _add_use(locked, target, counted)
    reading = UsageReading.objects.create(
        home=locked.home,
        task=locked,
        occurrence=target,
        value=value,
        taken_at=taken_at,
        counted=counted,
        source=source,
        key=key,
        taken_by=actor if isinstance(actor, User) else None,
    )
    locked.usage_last, locked.usage_last_at = value, taken_at
    changelog.save(locked, update_fields=["usage_last", "usage_last_at", "updated_at"])
    task.usage_last, task.usage_last_at = value, taken_at
    _prune(locked)
    return Recorded(reading, True)


def takes_closing_reading(occurrence: Occurrence) -> bool:
    """A time done of a task by use whose counter may still be given: no reading since."""
    if not occurrence.task.counts_use or occurrence.status != Status.DONE:
        return False
    following = Occurrence.objects.filter(follows=occurrence).first()
    return following is None or (
        following.is_open and not following.usage_used and not following.readings.exists()
    )


def _target(task: Task, closing: Occurrence | None) -> Occurrence | None:
    """The time a reading counts on: the open one, or the time just done it closes."""
    rows = Occurrence.objects.select_for_update()
    if closing is None:
        found: Occurrence | None = rows.filter(task=task, status__in=OPEN_STATUSES).first()
        return found
    closed = rows.filter(pk=closing.pk, task=task).first()
    if closed is None or closed.status != Status.DONE:
        raise ValidationError(_("The counter of a time can be given once it is done."))
    following = rows.filter(follows=closed).first()
    if following is not None and (
        not following.is_open or following.usage_used or following.readings.exists()
    ):
        raise ValidationError(
            {
                "reading": _(
                    "Readings came in since this time was done: give the counter on the "
                    "page of the task."
                )
            }
        )
    done: Occurrence = closed
    return done


def start_from(task: Task, value: Decimal | None, taken_at: datetime.datetime | None) -> None:
    """The last reading of a task brought by an import: the next one counts from it.

    No reading row is made and no use is counted; a value out of range is refused.
    """
    if value is None or not task.counts_use:
        return
    _check_value(value)
    if taken_at is not None:
        if timezone.is_naive(taken_at):
            raise ValidationError({"usage_last_at": _("Give the time zone of the reading.")})
        if taken_at > timezone.now() + FUTURE_MARGIN:
            raise ValidationError({"usage_last_at": _("The reading cannot be in the future.")})
    task.usage_last, task.usage_last_at = value, taken_at
    changelog.save(task, update_fields=["usage_last", "usage_last_at", "updated_at"])


def threshold_changed(task: Task, before: Decimal | None) -> None:
    """A threshold lowered to the use already counted makes the open time due today."""
    from housecairn.tasks import services

    threshold = task.usage_threshold
    if threshold is None or before == threshold:
        return
    current = (
        Occurrence.objects.select_for_update().filter(task=task, status__in=OPEN_STATUSES).first()
    )
    if current is None:
        return
    was_reached = before is not None and current.usage_used >= before
    if current.usage_used >= threshold and not was_reached:
        fields = _due_today(task, current, services.today())
        if fields:
            changelog.save(current, update_fields=[*fields, "updated_at"])


def carry_back(reopened: Occurrence, withdrawn: Occurrence) -> None:
    """An undo takes the next time back: the use it counted returns to the time reopened."""
    if not withdrawn.usage_used and not withdrawn.readings.exists():
        return
    total = reopened.usage_used + withdrawn.usage_used
    if total > USAGE_COUNT_MAX:
        # Said, never cut (docs/adr/0113): the sum would not fit the count of a time.
        raise ValidationError(
            _("The use counted since is too large to be taken back: this can no longer be undone.")
        )
    reopened.usage_used = total
    UsageReading.objects.filter(occurrence=withdrawn).update(occurrence=reopened)


def number(value: Decimal) -> str:
    """A counter value as people read it: no decimals when it is whole, in their language."""
    whole = value == value.to_integral_value()
    return formats.number_format(value, decimal_pos=0 if whole else 2, use_l10n=True)


def amount(value: Decimal, unit: str) -> str:
    """A quantity of use with its unit, in the language of the request: "500 hours"."""
    from housecairn.tasks.models import UsageUnit

    count = int(value) if value == value.to_integral_value() else 2
    shown = number(value)
    if unit == UsageUnit.HOUR:
        text = ngettext("%(n)s hour", "%(n)s hours", count)
    elif unit == UsageUnit.CYCLE:
        text = ngettext("%(n)s cycle", "%(n)s cycles", count)
    elif unit == UsageUnit.USE:
        text = ngettext("%(n)s use", "%(n)s uses", count)
    elif unit == UsageUnit.LITRE:
        text = ngettext("%(n)s litre", "%(n)s litres", count)
    elif unit == UsageUnit.CUBIC_METRE:
        text = ngettext("%(n)s cubic metre", "%(n)s cubic metres", count)
    else:
        return shown
    return text % {"n": shown}


def rule_text(threshold: Decimal, unit: str, *, with_calendar: bool) -> str:
    """The use part of the repetition of a task, in a sentence."""
    if with_calendar:
        return _("Or after %(amount)s, whichever comes first.") % {
            "amount": amount(threshold, unit)
        }
    return _("Comes back after %(amount)s.") % {"amount": amount(threshold, unit)}

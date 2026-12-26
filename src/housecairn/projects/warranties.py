"""The warranties that follow the reception of works, as reminders (docs/adr/0111).

The three terms are those of French law: the guarantee of completion (one year), the
guarantee of good working order of the removable equipment (two years) and the ten-year
guarantee of the contractor. Nothing here says a home is in France: a person who lives
elsewhere unticks the terms that do not apply, and the reminder of each says whose rule it
is and when its source was read.
"""

import datetime

from django.utils.formats import date_format
from django.utils.translation import gettext as _

from housecairn.projects.models import WARRANTY_YEARS

# A reminder falls this many days before the end of its warranty, so that the letter that
# claims it can still be sent in time.
LEAD_DAYS = 30
# The day the sources below were read (Service-Public.fr, pages F2958 and F2034).
SOURCE_READ_ON = datetime.date(2026, 12, 26)
MAX_TITLE = 200


def label(years: int) -> str:
    """The name of the warranty of a term, in the language of the request."""
    if years == 1:
        return _("One-year warranty (completion)")
    if years == 2:
        return _("Two-year warranty (equipment)")
    if years == 10:
        return _("Ten-year warranty (structure)")
    raise ValueError(years)  # pragma: no cover - a programming error


def choices() -> list[tuple[int, str]]:
    return [(years, label(years)) for years in WARRANTY_YEARS]


def add_years(day: datetime.date, years: int) -> datetime.date:
    """`day` plus whole years; the 29th of February becomes the 28th."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def ends_on(received_on: datetime.date, years: int) -> datetime.date:
    return add_years(received_on, years)


def reminder_day(end: datetime.date, today: datetime.date) -> datetime.date:
    """The day to be reminded: `LEAD_DAYS` before the end, and no earlier than today."""
    return max(end - datetime.timedelta(days=LEAD_DAYS), today)


def title(years: int, end: datetime.date, project: str) -> str:
    """The title of a reminder; cut to the length a task allows, the project name first.

    The whole title is one translatable string, so a language puts its own punctuation
    and word order around the project name.
    """
    text = _("%(warranty)s ends on %(day)s: %(project)s")
    values = {
        "warranty": label(years),
        "day": date_format(end, "DATE_FORMAT"),
        "project": "",
    }
    room = MAX_TITLE - len(text % values)
    if room <= 0:
        return (text % values).rstrip(" :")[:MAX_TITLE]
    values["project"] = project[:room]
    return text % values


def notes(years: int, end: datetime.date) -> str:
    """What the reminder says: the end, what to do, and whose rule it is."""
    what = {
        1: _("Every defect that appeared during the first year is repaired by the contractor."),
        2: _("The contractor repairs or replaces the removable equipment that fails in two years."),
        10: _("The contractor repairs the damage to the structure that appears in ten years."),
    }[years]
    day = date_format(end, "DATE_FORMAT")
    claim = _(
        "The warranty ends on %(day)s. %(what)s "
        "To claim it, write to the contractor by registered letter."
    )
    source = _(
        "Rule of France, from Service-Public.fr (F2958, F2034), read on %(read)s. "
        "Elsewhere the terms differ."
    )
    read = date_format(SOURCE_READ_ON, "DATE_FORMAT")
    return f"{claim % {'day': day, 'what': what}}\n\n{source % {'read': read}}"

"""Projects to start from: moving in, preparing a sale (docs/adr/0111).

A start is a title, a goal and a short list of dated tasks, nothing more: it is the same
project a person would have typed, with the first steps already planned. The words are in the
catalog of the app, so the tasks are made in the language of the person who starts it. A
start holds no rule of any country.
"""

from dataclasses import dataclass

from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Step:
    """A task of a start, planned this many days after the project is made."""

    title: str | Promise
    days: int


@dataclass(frozen=True)
class Start:
    slug: str
    name: str | Promise
    goal: str | Promise
    steps: tuple[Step, ...]


STARTS: tuple[Start, ...] = (
    Start(
        "moving-in",
        _("Moving in"),
        _("The first steps in a new home, so that nothing is forgotten."),
        (
            Step(_("Read the water, power and gas meters"), 3),
            Step(_("Change the locks"), 7),
            Step(_("Test the smoke alarms"), 7),
            Step(_("Find the water, gas and power shut-offs"), 14),
        ),
    ),
    Start(
        "preparing-the-sale",
        _("Preparing the sale"),
        _("What to have ready before the first visit."),
        (
            Step(_("List the diagnostics the sale requires and order them"), 14),
            Step(_("Gather the invoices, manuals and warranties of the home"), 14),
            Step(_("List the small repairs to do before the visits"), 21),
            Step(_("Do the small repairs"), 45),
        ),
    ),
)


def start_named(slug: str | None) -> Start | None:
    """The start of this name, or None for an empty or unknown one."""
    return next((start for start in STARTS if start.slug == slug), None)

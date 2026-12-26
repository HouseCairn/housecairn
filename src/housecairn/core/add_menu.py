"""The sheet of the "+" of the navigation: what can be added, by role (docs/adr/0104).

Five entries, each one the form that already exists. The sheet is a page too
(`core:add`), so the "+" works without script; the bar shows the same entries in a dialog
when script is there. A role that cannot write keeps the one entry it may use, reporting a
problem; a person with no open home has no "+".
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.http import HttpRequest
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from housecairn.core import navigation
from housecairn.homes.models import WRITE_ROLES


@dataclass(frozen=True)
class AddEntry:
    label: Any
    text: Any
    url: str
    icon: str


@dataclass(frozen=True)
class AddMenu:
    """The "+" for one home: the page of the sheet and its entries."""

    url: str
    entries: list[AddEntry]


def entries(home_id: UUID, writes: bool) -> list[AddEntry]:
    """The entries of the sheet for a home, by whether the person's role writes."""
    kwargs = {"home_id": home_id}
    result: list[AddEntry] = []
    if writes:
        result.append(
            AddEntry(
                _("A task"),
                _("To do once or on a schedule"),
                reverse("tasks:create", kwargs=kwargs),
                "tasks",
            )
        )
    result.append(
        AddEntry(
            _("A problem to report"),
            _("Something is broken or leaking"),
            reverse("reports:create", kwargs=kwargs),
            "flag",
        )
    )
    if writes:
        result += [
            AddEntry(
                _("A piece of equipment"),
                _("Boiler, ventilation, washing machine…"),
                reverse("rooms:item-add", kwargs=kwargs),
                "item",
            ),
            AddEntry(
                _("A project"),
                _("Several tasks and a budget"),
                reverse("projects:create", kwargs=kwargs),
                "projects",
            ),
            AddEntry(
                _("Something to restock"),
                _("Filter, batteries, bulbs… for the home"),
                reverse("stock:create", kwargs=kwargs),
                "stock",
            ),
        ]
    return result


def for_request(request: HttpRequest, *, with_next: bool = False) -> AddMenu | None:
    """The "+" of the page: for the home of its address, else the current home; None without one.

    With `with_next`, each entry carries the page as its `next`: a form opened from the root of a
    section comes back to it. A record, a form or an error page is not one: the page of an
    unknown address must not be a place to come back to, and a page without a list leaves the
    new record to open (docs/adr/0053).
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return None
    from housecairn.homes import current

    found = current.for_request(request)
    match = getattr(request, "resolver_match", None)
    raw = match.kwargs.get("home_id") if match else None
    home = found.find(raw) if raw else found.home
    if home is None:
        return None
    writes = found.roles.get(home.pk) in WRITE_ROLES
    listed = entries(home.pk, writes)
    if with_next and match is not None and match.view_name != "add":
        here = navigation.current_path(request)
        listed = [
            AddEntry(e.label, e.text, navigation.with_next(e.url, here), e.icon) for e in listed
        ]
    return AddMenu(reverse("add", kwargs={"home_id": home.pk}), listed)

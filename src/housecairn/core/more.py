"""The content of More, in four groups: Home, Me, Instance and Help (docs/adr/0017, 0104).

Seven entries are the page of More (`main`); everything else, the technical settings,
is on the page "Advanced settings" it links to. Nothing is left without a way in. The
actions that cannot be taken back (delete an account, delete or export a home) are not
here: they are at the bottom of their own page.
"""

from dataclasses import dataclass, field
from typing import Any

from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from housecairn.core import about_links
from housecairn.core.help import docs_page_url

HOME, ME, INSTANCE, HELP = "home", "me", "instance", "help"


@dataclass(frozen=True)
class Entry:
    label: Any
    url: str
    text: Any = ""
    # A count shown next to the label, "Problems (2)"; 0 shows nothing.
    badge: int = 0
    # The icon of the page of More (`templates/components/icon.html`).
    icon: str = ""
    # The page is another site, opened in a new tab.
    external: bool = False
    # One of the seven entries of the page of More; the others are in Advanced settings.
    main: bool = False


@dataclass(frozen=True)
class Group:
    key: str
    label: Any
    entries: list[Entry] = field(default_factory=list)


def is_administrator(user: Any) -> bool:
    """Who administers the instance (docs/adr/0022): staff and superuser."""
    return bool(getattr(user, "is_staff", False) and getattr(user, "is_superuser", False))


def groups(user: Any, home_id: Any = None, reports_waiting: int = 0) -> list[Group]:
    """Every group of More for this person; the Home group is about `home_id`, if any.

    `reports_waiting` is the number of reports waiting for them in that home. `main` and
    `advanced` split the result between the page of More and Advanced settings.
    """
    home: list[Entry] = []
    if home_id:
        kwargs = {"home_id": home_id}
        home = [
            Entry(
                _("Home settings"),
                reverse("homes:detail", kwargs=kwargs),
                _("Name, currency, hemisphere, export"),
                icon="home",
                main=True,
            ),
            Entry(
                _("Household and roles"),
                reverse("homes:household", kwargs=kwargs),
                _("Members and rights"),
                icon="users",
                main=True,
            ),
            Entry(
                _("Problems"),
                reverse("reports:list", kwargs=kwargs),
                _("Problems reported in this home"),
                reports_waiting,
                icon="flag",
                main=True,
            ),
            Entry(
                _("Contractors"),
                reverse("tasks:contractors", kwargs=kwargs),
                _("Trades and companies"),
                icon="hardhat",
                main=True,
            ),
            Entry(
                _("QR labels"),
                reverse("labels:list", kwargs=kwargs),
                _("Print stickers"),
                icon="qr",
            ),
            # Off by default; documents of Paperless become papers (docs/adr/0114).
            Entry(
                "Paperless-ngx",
                reverse("tasks:paperless", kwargs=kwargs),
                _("Documents kept in Paperless"),
                icon="plug",
            ),
        ]
    home.append(
        Entry(
            _("My homes"),
            reverse("homes:list"),
            _("Switch or add a home"),
            icon="homes",
        )
    )
    me = [
        Entry(
            _("My account"),
            reverse("profile"),
            _("Your display name"),
            icon="user",
            main=True,
        ),
        Entry(
            _("Notifications"),
            reverse("notifications:index"),
            _("Reminder channels and times"),
            icon="bell",
            main=True,
        ),
        Entry(
            _("Display preferences"),
            reverse("display-preferences"),
            _("Language and layout"),
            icon="sliders",
        ),
        Entry(
            _("Calendar in another application"),
            reverse("calendar:feeds"),
            _("Secret calendar feeds"),
            icon="calendar",
        ),
        Entry(
            _("API tokens"),
            reverse("api-tokens:list"),
            _("Home Assistant and other tools"),
            icon="key",
        ),
        Entry(
            _("Security and sign-in"),
            reverse("more-security"),
            _("Password, passkeys, account"),
            icon="shield",
        ),
    ]
    result = [Group(HOME, pgettext_lazy("group of More", "Home"), home), Group(ME, _("Me"), me)]
    if is_administrator(user):
        result.append(
            Group(
                INSTANCE,
                _("Instance"),
                [
                    Entry(
                        _("Instance administration"),
                        reverse("instance:overview"),
                        _("Accounts, invitations, settings, activity log"),
                        icon="server",
                    )
                ],
            )
        )
    result.append(
        Group(
            HELP,
            _("Help"),
            [
                Entry(
                    _("Help"),
                    docs_page_url("", translation.get_language()),
                    _("A guide to every screen"),
                    icon="help",
                    main=True,
                ),
                Entry(
                    _("Guide"),
                    reverse("guide:index"),
                    _("Try an example home"),
                    icon="book",
                ),
                Entry(
                    _("API documentation"),
                    reverse("api-docs"),
                    _("OpenAPI schema and test interface"),
                    icon="code",
                ),
                Entry(
                    _("iOS app (TestFlight beta)"),
                    about_links.TESTFLIGHT_URL,
                    _("Beta on your iPhone"),
                    icon="phone-download",
                    external=True,
                ),
                Entry(_("About"), reverse("about"), "", icon="info"),
            ],
        )
    )
    return result


def main(user: Any, home_id: Any = None, reports_waiting: int = 0) -> list[Entry]:
    """The seven entries of the page of More, in the order of the groups."""
    return [e for g in groups(user, home_id, reports_waiting) for e in g.entries if e.main]


def main_groups(user: Any, home_id: Any = None, reports_waiting: int = 0) -> list[Group]:
    """The page of More as groups (the home, me, help): each with its main entries only."""
    kept = [
        Group(g.key, g.label, [e for e in g.entries if e.main])
        for g in groups(user, home_id, reports_waiting)
    ]
    return [g for g in kept if g.entries]


def advanced(user: Any, home_id: Any = None, reports_waiting: int = 0) -> list[Group]:
    """The groups of Advanced settings: every entry that is not on the page of More."""
    rest = [
        Group(g.key, g.label, [e for e in g.entries if not e.main])
        for g in groups(user, home_id, reports_waiting)
    ]
    return [g for g in rest if g.entries]

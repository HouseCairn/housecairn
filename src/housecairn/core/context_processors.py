"""Context of the application shell: the entries of the navigation (docs/adr/0017, 0104).

The bar at the bottom of a phone and the column on the left of a computer carry the same
entries: To do, Home, the "+" that opens the sheet of what can be added, Stock and More.
The entry marked as current follows the tree of the application: a page belongs to the
entry whose root leads to it. Projects and Budget are pages of Home.
"""

from collections.abc import Callable
from typing import Any

from django.http import HttpRequest
from django.urls import Resolver404, ResolverMatch, reverse

from housecairn.core import add_menu, navigation
from housecairn.core.prefix import resolve_url

# Sections of the tree of the application. The bar has fewer entries: Projects and Budget
# are pages of Home (`BAR_ENTRY`), while the selector of the homes still opens each on its root.
TODAY, ROOMS, STOCK, PROJECTS, BUDGET, MORE, ADD = (
    "today",
    "rooms",
    "stock",
    "projects",
    "budget",
    "more",
    "add",
)

# The entry of the bar that marks each section.
BAR_ENTRY = {
    TODAY: "todo",
    ROOMS: "home",
    PROJECTS: "home",
    BUDGET: "home",
    STOCK: "stock",
    MORE: "more",
    # The page of the "+" marks no entry: the "+" is an action, not a place.
    ADD: "",
}

# Pages of an application namespace that belong to More rather than to its section:
# the contractors of a home (More, Home), the display preferences and the calendar
# feeds of the person (More, Me).
_IN_MORE = ("tasks:contractor", "calendar:feeds", "calendar:regenerate", "calendar:revoke")

# The roots of the sections and their tabs, the pages without a back link (design
# guide, Return rule), and the entry pages that lead to them. On a phone only these keep
# the brand in the app bar; every other page starts with its back link, then its title
# (design/patterns.md, Header).
SECTION_ROOTS = frozenset(
    {
        "index",
        "tasks",
        "tasks:today",
        "tasks:list",
        "calendar:index",
        "calendar:week",
        "calendar:month",
        "calendar:year",
        "rooms",
        "rooms:list",
        "stock",
        "stock:list",
        "projects",
        "projects:list",
        "budget",
        "budget:overview",
        "more",
    }
)


def nav_section(request: HttpRequest) -> str:
    """The section of the tree that matches the page being shown ("" on an error page).

    With a safe `next`, the section is that of the origin: a room opened from the budget
    keeps Budget marked, so the bar never changes tab under the finger (design guide,
    "Back link and breadcrumbs").
    """
    match = getattr(request, "resolver_match", None)
    if match is None:
        return ""
    origin = navigation.safe_next(request)
    if origin is not None:
        try:
            return section_of(resolve_url(origin))
        except Resolver404:
            pass
    return section_of(match)


def section_of(match: ResolverMatch) -> str:
    """The section a route belongs to, in the tree of the application."""
    view = match.view_name
    if view == "add":
        return ADD
    if view.startswith(_IN_MORE):
        return MORE
    if view in ("index", "tasks") or match.namespace in ("tasks", "calendar"):
        return TODAY
    if match.namespace == "stock" or view == "stock":
        return STOCK
    if match.namespace == "rooms" or view == "rooms":
        return ROOMS
    if match.namespace == "projects" or view == "projects":
        return PROJECTS
    if match.namespace == "budget" or view == "budget":
        return BUDGET
    return MORE


def is_section_root(request: HttpRequest) -> bool:
    """Whether the page is a root of its section (or a tab of one): it keeps the brand.

    A page that resolved to no route (an error page) counts as a root: it has no back link
    either, and must not start with nothing.
    """
    match = getattr(request, "resolver_match", None)
    return match is None or match.view_name in SECTION_ROOTS


def _home_id(request: HttpRequest) -> Any:
    """The home in the address of the page, if it has one."""
    match = getattr(request, "resolver_match", None)
    return match.kwargs.get("home_id") if match else None


def _entry(request: HttpRequest, route: str, entry: str) -> str:
    """The root of a section in the home being viewed, else its entry page."""
    home_id = _home_id(request)
    if home_id:
        return reverse(route, kwargs={"home_id": home_id})
    return reverse(entry)


def today_url(request: HttpRequest) -> str:
    """Address of the To do entry: its page in the home being viewed, else the index."""
    home_id = _home_id(request)
    if home_id:
        return reverse("tasks:today", kwargs={"home_id": home_id})
    return reverse("index")


def rooms_url(request: HttpRequest) -> str:
    """Address of the Home entry: the rooms of the home being viewed, else the entry page."""
    return _entry(request, "rooms:list", "rooms")


def stock_url(request: HttpRequest) -> str:
    """Address of the Stock entry: the stock of the home being viewed, else the entry page."""
    return _entry(request, "stock:list", "stock")


def stock_to_buy_count(request: HttpRequest) -> Callable[[], int]:
    """The number on the Stock entry: what is to buy in the home of the page (docs/adr/0108).

    A callable, which the template calls only where the navigation is drawn, and which works
    the count out once per request: a page without the bar (sign-in, an error page) pays
    nothing. The home is the one in the address, else the current home, among the open homes
    of the person only; a role that only reads sees the same number.
    """
    memo: list[int] = []

    def count() -> int:
        if not memo:
            memo.append(_stock_to_buy_count(request))
        return memo[0]

    return count


def _stock_to_buy_count(request: HttpRequest) -> int:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return 0
    from housecairn.homes import current
    from housecairn.stock import to_buy

    found = current.for_request(request)
    raw = _home_id(request)
    home = found.find(raw) if raw else found.home
    return to_buy.count(home) if home is not None else 0


def todo_late_count(request: HttpRequest) -> Callable[[], int]:
    """The number on the To do entry: the tasks that are late in the home of the page.

    A callable, like `stock_to_buy_count`: worked out once per request, and only where the
    navigation is drawn. Nothing at zero.
    """
    memo: list[int] = []

    def count() -> int:
        if not memo:
            memo.append(_todo_late_count(request))
        return memo[0]

    return count


def _todo_late_count(request: HttpRequest) -> int:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return 0
    from housecairn.homes import current
    from housecairn.tasks import services

    found = current.for_request(request)
    raw = _home_id(request)
    home = found.find(raw) if raw else found.home
    if home is None:
        return 0
    day = services.today()
    return services.open_occurrences(home, day=day).filter(due_on__lt=day).count()


def home_switcher(request: HttpRequest, section: str) -> dict[str, Any] | None:
    """The selector of the current home in the app bar: from two homes on, else None.

    It names the home of the page when its address has one, else "All homes" on Today
    when chosen, else the current home. "All homes" is offered on Today only: the other
    sections show one home at a time.
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return None
    from housecairn.homes import current

    found = current.for_request(request)
    if not found.has_selector:
        return None
    match = getattr(request, "resolver_match", None)
    shown = found.find(_home_id(request)) if _home_id(request) else None
    if shown is None and match is not None and match.view_name == "calendar:week":
        shown = found.find(request.GET.get("home", "")) if request.GET.get("home") else None
    on_today = section == TODAY
    all_shown = shown is None and on_today and found.all_homes
    if shown is None and not all_shown:
        shown = found.home
    return {
        "homes": found.homes,
        "shown": shown,
        "all_offered": on_today,
        "all_shown": all_shown,
        "next": navigation.current_path(request),
    }


def lone_home_name(request: HttpRequest) -> str:
    """The name of the home on a phone's app bar, when there is no selector (one home only).

    From two homes on, the selector names the home; with none, nothing is named.
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return ""
    from housecairn.homes import current

    found = current.for_request(request)
    if found.has_selector:
        return ""
    raw = _home_id(request)
    home = found.find(raw) if raw else found.home
    return home.name if home is not None else ""


def shell(request: HttpRequest) -> dict[str, Any]:
    """Context of the application shell: the entry marked as current and the addresses."""
    section = nav_section(request)
    return {
        "home_switcher": home_switcher(request, section),
        "lone_home_name": lone_home_name(request),
        "nav_section": BAR_ENTRY.get(section, ""),
        "section_root": is_section_root(request),
        "today_url": today_url(request),
        "rooms_url": rooms_url(request),
        "stock_url": stock_url(request),
        "stock_to_buy_count": stock_to_buy_count(request),
        "todo_late_count": todo_late_count(request),
        "add_menu": add_menu.for_request(
            request,
            with_next=getattr(request, "resolver_match", None) is not None
            and is_section_root(request),
        ),
    }

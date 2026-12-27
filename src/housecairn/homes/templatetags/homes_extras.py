"""The banners of a home, on every page of it: archived (docs/adr/0089), and View only."""

from typing import Any

from django import template

from housecairn.homes import services
from housecairn.homes.models import Role
from housecairn.homes.scoping import OPENED_HOME

register = template.Library()


@register.inclusion_tag("homes/_archived_banner.html", takes_context=True)
def archived_banner(context: dict[str, Any]) -> dict[str, Any]:
    """The banner when the page is one of an archived home, else nothing.

    The home is the one the view opened from the address (`HomeScopedMixin.get_home`): a page
    of a home that is not archived costs no query. The page that refuses a change says the same
    thing itself, so it has no banner.
    """
    request = context.get("request")
    home = getattr(request, OPENED_HOME, None)
    if request is None or home is None or home.archived_at is None:
        return {}
    if context.get("archived_refused"):
        return {}
    return {"home": home, "is_owner": services.is_owner(request.user, home), "request": request}


@register.inclusion_tag("homes/_view_only_banner.html", takes_context=True)
def view_only_banner(context: dict[str, Any]) -> dict[str, Any]:
    """The line of a person with the View only role, on every page of the home.

    The buttons that change something are not there for them, and nothing said why. An
    archived home says its own thing (`archived_banner`): no second line there.
    """
    request = context.get("request")
    home = getattr(request, OPENED_HOME, None)
    if request is None or home is None or home.archived_at is not None:
        return {}
    if services.role_of(request.user, home) != Role.READ_ONLY:
        return {}
    return {"home": home}


@register.simple_tag(takes_context=True)
def refused_as_view_only(context: dict[str, Any]) -> bool:
    """Whether a 403 is the refusal of a change by someone who may look at the home.

    The home is the one the view opened from the address before it refused the change
    (`HomeScopedMixin.get_home`); a page that never opened one is a plain refusal.
    """
    request = context.get("request")
    home = getattr(request, OPENED_HOME, None)
    if request is None or home is None:
        return False
    return services.role_of(request.user, home) == Role.READ_ONLY

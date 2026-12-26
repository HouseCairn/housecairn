from typing import Any

from django import template

register = template.Library()


@register.inclusion_tag("logbook/_row.html")
def logbook_row(home: Any) -> dict[str, Any]:
    """The row of the page of the home that leads to the logbook (docs/adr/0116)."""
    return {"home": home}


@register.inclusion_tag("logbook/_claim.html", takes_context=True)
def claim_action(context: dict[str, Any], kind: str, target: Any) -> dict[str, Any]:
    """On the page of a room or an item: the claim file that starts from it."""
    return {"home": context["home"], "kind": kind, "target": target, "request": context["request"]}

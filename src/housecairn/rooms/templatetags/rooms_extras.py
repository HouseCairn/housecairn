"""What the sheet of an item adds about its life: purchase, replacement (docs/adr/0107)."""

from decimal import Decimal
from typing import Any

from django import template

from housecairn.rooms import services
from housecairn.rooms.models import Item

register = template.Library()


@register.simple_tag
def item_life(item: Item, journal_cost: Any = None) -> dict[str, Any]:
    """The facts of the life of an item that the sheet shows, only what there is.

    `owned` is the purchase price and the real cost of everything done on the item (and on
    the items it replaced), when both are known; with no price it is empty.
    """
    chain = services.chain_of(item)
    index = chain.index(item)
    successor = item.replaced_by if item.replaced_by_id else None
    owned: Decimal | None = None
    if item.purchase_price is not None and getattr(journal_cost, "with_cost", False):
        owned = item.purchase_price + journal_cost.total
    return {
        "replaces": chain[index - 1] if index else None,
        "replaced_by": successor if successor is not None and not successor.is_deleted else None,
        "owned": owned,
    }

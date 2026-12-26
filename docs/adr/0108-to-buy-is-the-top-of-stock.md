# 0108. To buy is the top of Stock, worked out, with stock items only

- Status: accepted
- Date: 2026-12-26
- Completes: [0038](0038-stock-suppliers-and-movements.md) (the stock) and
  [0053](0053-target-navigation-and-return-rule.md) (where a screen leads)

## Context

What a home has to buy had no screen of its own: a filter of the stock, **To buy**, showed the
items at or below their threshold, and Today ignored the stock. A person at the shop needs one
list: what ran low, what the tasks of the coming weeks need, and what someone noted. A general
shopping list was considered and refused: it is a second product (food, aisles, prices), it
duplicates tools made for it, and a line of free text never meets the stock that a task draws
from when it is done.

## Decision

**The Stock screen opens on a section, To buy, worked out on each reading.** An item is on it
when:

1. its quantity is at or below its threshold (the rule of `is_low`);
2. the tasks with an open occurrence due within 30 days, or late, list it for more than there
   is in stock (the shortfall; one task counts once, however many occurrences it has open);
3. someone put it there by hand: `Article.wanted_quantity`, a nullable quantity. It is not a
   list, only one number on the item.

The rows are ordered running low first, then what tasks need, then what was asked by hand, and
each says why. **Bought** asks for a quantity (the one proposed to start) and writes an entry
in the ledger of the item (`record_movement`), which clears `wanted_quantity`: any entry in
stock settles the request, an exit does not. The price paid stays in the budget tools.

**The quantity proposed** is what leaves the item off the list once bought and once the tasks
due soon took their share: the needs of those tasks, plus the threshold and one unit, less the
stock (at least one, and at least what was asked by hand). **Bought** carries the stock the
person saw; under the lock of the item, a stock that is not that one means the same sending
already went through, and nothing is written. **Undo** (a banner after **Bought**) writes an
exit of the same quantity under an id derived from the entry, so a second undo writes nothing,
and puts back the request by hand the entry had settled; it is refused when the stock no longer
holds the quantity. **Share the list** gives plain text to copy; each row of the whole stock has
a **+** that puts the item on the list.

**Only a stock item can be added by hand**, from its own page or by its name in the section:
a name that matches an item (ignoring case) puts that item on the list, any other name makes
the item, with its name alone. There is no free text, no aisle and no price.

**Today says it once**: when a task due within 7 days lacks stock, a line above the tasks
counts the items and names the first task, and leads to Stock.

The column is in the API (`wanted_quantity`, writable) and in the sync protocol like the other
columns of an item, and in the archives (`null` when an older archive lacks it). The badge on
the Stock entry of the navigation is the number of rows of the home of the page (or the current
home), nothing at zero, "99+" on the pill from a hundred; the name of the link says the number
("Stock, 3 to buy"). It is worked out lazily, once per request, and only where the navigation
is drawn: two queries (the tasks due soon, the items), three when a task is due.

## Consequences

- One migration, `stock 0009`, in the one app whose tables change.
- The list is computed, never stored: nothing to keep in step with the tasks.
- The undo of **Bought** is an exit, never an erasure: the ledger keeps both lines.

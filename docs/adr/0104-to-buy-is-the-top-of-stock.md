# 0104. To buy is the top of Stock, worked out, with stock items only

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

**Only a stock item can be added by hand**, from its own page or by its name in the section:
a name that matches an item (ignoring case) puts that item on the list, any other name makes
the item, with its name alone. There is no free text, no aisle and no price.

**Today says it once**: when a task due within 7 days lacks stock, a line above the tasks
counts the items and names the first task, and leads to Stock.

The column is in the API (`wanted_quantity`, writable) and in the sync protocol like the other
columns of an item, and in the archives (`null` when an older archive lacks it). The badge on
the Stock entry of the navigation is the number of rows; it is added with the navigation.

## Consequences

- One migration, `stock 0009`, in the one app whose tables change.
- The list is computed, never stored: nothing to keep in step with the tasks.
- An undo of **Bought** is not offered: a wrong entry is corrected by a movement, as everywhere
  in the stock.

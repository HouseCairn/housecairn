# 0107. The life of an item: its price, and its replacement

- Status: accepted
- Date: 2026-12-26
- Completes: [0029](0029-rooms-items-and-room-memory.md) (items) and
  [0080](0080-manufacturers-warranty-of-an-item.md) (purchase date and warranty)

## Context

An item had a purchase date and no price: nobody could say what the boiler cost, nor what it
cost to keep it for twelve years. And an item could not end. The boiler that is replaced
was deleted, with the twelve years of upkeep that proved it was serviced, or it stayed in the
lists beside its successor, with its tasks, until someone cleaned up by hand. The sheet of an
item already reads what was done on it (its history, with the real cost of each entry); this record
gives it what it lacks to answer "what did it cost me, and what became of it".

## Decision

**Four fields on `rooms.Item`, one migration.**

- `purchase_price` (up to 12 digits, 2 decimals, not negative) and `purchase_place` (120
  characters): what it cost and where it was bought. The currency is the one of the home.
  They sit beside `purchased_on` in a folded **Purchase** part of the form.
- `retired_on` (a date) and `replaced_by` (an item of the same home): the end of its life. A
  retired item keeps its record, its photos, its stock links and its label, and leaves the
  lists: Equipment, the items of a room and the room's item count. The search still finds
  it, and the sheet of its successor links to it. `replaced_by` needs `retired_on`; the chain
  of replacements never loops; taking `retired_on` off brings the item back and clears
  `replaced_by`; deleting the successor leaves the old item retired and clears the link.

**Replacing is one action, not a form of fields.** **Replace** on the sheet of an item opens a
short form (the new name, brand, model, purchase date, and the day the old one is retired,
today when empty). One transaction makes the new item in the same room with the same type,
moves to it every task of the old one that still has an open occurrence, retires the old one
and links the two, and writes the audit line `item.replaced`. `POST
/api/v1/homes/<id>/items/<id>/replace/` does the same. The old item can be edited like any
other, so **End of life** in its form can also retire an item that is not replaced.

**Tasks move; their history moves with them, and stays readable on both sides.** A task is
a row with its occurrences: moving the task moves what was done. So the history of an item
is read along its chain of replacements. A running item tells its own history and that of the
items it replaced. A retired item that was replaced tells the history of its whole chain up
to the day it was retired, so the work done on its successor afterwards is not counted for
it. The yearly cost and the line "real cost" of the history are computed on that same set.
`tasks.agenda.HistoryFilter` gets an `items` list for it.

**The cost of owning an item is the price plus the real cost.** When an item has a purchase
price and the history has a real cost, its sheet says the sum, once. Nothing is shown when
there is no price. The real cost stays the one of ADR 0090 to 0092: the stock used, the
labour and the material of each task done.

**What an archive of before holds.** The four fields are in the export (format version 4
unchanged, the published schema regenerated) and optional in the archives of every version:
a restore gives `null`, empty, `null` and `null`, as the migration does to the rows already
there (ADR 0093). The sync API reads and writes them through its generic field map, and the
web and the API forms say the same (ADR 0003).

## Consequences

- Only the open work moves. A one-off task already done stays with the item it was done
  on, and shows in the history of both through the chain.
- The warranty reminders of the All homes screen and of `GET /api/v1/me/home/` leave retired
  items out, like the lists.
- The item pickers of the task form are unchanged: a task can still be given to a retired
  item. Leaving retired items out of them is a follow-up.
- The stock items linked to an item are not moved: they fit an item by its model, which a new
  item may not share. The new sheet offers **Link a stock item** as before.
- The mobile app reads the new fields as unknown fields until it has them (ADR 0077): it
  keeps them untouched and does not show them.

## Alternatives

- **Copy the tasks to the new item and close the old ones**: keeps the history strictly on
  the old item, at the price of closing open occurrences that were not done, and of one
  more task per task in the history of the home. Rejected.
- **A table of purchases** (price per line, several purchases of one item): a second source
  of truth for a number most people type once. Rejected; the real money of an item is the
  real cost of its tasks, and the purchase is typed once.
- **A status field** (`active`, `retired`) next to a date: two fields for one fact.
  Rejected; the date is the fact, and `is_retired` reads it.

# Item

One piece of equipment or one surface (a wall, a floor), at
`/h/<home id>/items/<item id>/`.

The page shows what is to do first, then what describes the item, then its photos, then
what was done. A block with nothing in it is not shown; members and managers still see the
actions that fill it.

The card at the top shows what you noted: brand and model, serial number, purchase date, price and
place (with the sum of the price and of the real cost of everything done on the item, once
there is both), installation date, the manufacturer's warranty (a label with its end tells whether it is still running,
then its duration, its start and who gives it), the maintenance
contract (its provider is a link to the [sheet](contractor.md) of the contractor, then the
number and the link of the contract) and notes. Only
what is filled in is shown. An item that was replaced shows the day it was retired and a link to
the item that replaced it; the item that replaced it shows **Replaces** and a link back. The title has an icon, and under it
the room, the kind, the end of the warranty and the retirement are labels. The
actions are one row of buttons, each as wide as its text,
going on to a second line when it must, in the **More actions** fold at the end of the left column:
**Edit the item**, which opens the
[item form](item-form.md), the QR label, **Replace**, which opens the
[replace form](item-replace.md) (members and managers, not for an item already retired),
**Report a problem** and **Prepare a claim file**.

Below the card, in this order (on a computer the first two sections are the left column, the rest
the right one):

- **To do here**: the open tasks of the item, oldest date first, as the rows of To do with their round
  **Done** button, and **Add a task**;
- **Stock items**, described below;
- the **links** of the item;
- **Photos**; an item with no photo shows only **Add a photo** (members and managers);
- **Papers**: the invoice, the manual, the warranty and any other file kept with the item, each
  with its type, its date and its size, oldest first (see [Papers](task-files.md)); **Add a
  paper** opens the form, and a member who may only read sees the block only when it holds
  something;
- **History**: what was done on the item, the most recent first (up to twenty entries), each
  with its date, its outcome and its real cost, under one line: the number of entries and the
  real cost they add up to. Once the oldest entry is a year old or more, the line adds the
  yearly average. It is the same real cost as in the [history of the tasks](history.md). An
  item that replaced another also lists what was done on the one it replaced, and an item that
  was replaced lists what was done up to the day it was retired.

**Stock items** lists the stock items that fit the item: the name, the quantity in stock with its
unit and the unit price when there is one; each opens the [stock item](stock-item.md). It is the
same link as the **Compatible items** of the stock item, seen from the equipment. Members and
managers have three actions there:

- **Link a stock item** opens a page with the search field of the home's stock items that are not
  linked yet (without JavaScript, the list itself); pick one or several, then **Link**.
- **New stock item** opens the [form of a stock item](stock-item-form.md) with this item already
  chosen as compatible; once saved, you come back to the item.
- **Remove**, under a stock item, takes the link away. The stock item, its quantity and its
  movements stay in the stock.

View-only members see the section and none of the buttons.

**QR label** opens the [label](qr-label.md) of this item; **Make a QR label** makes it
when there is none, for members who may write. View-only members see the label and
print it. **Report a problem** opens the [report form](report-form.md) with the
**Where?** list already filled in with this item; every member sees it, view-only
members included. **Prepare a claim file** opens the [logbook](logbook.md#claim-file) on a claim
file for this item alone; every member sees it too, and the example home has none.

**Delete the item** (in the edit form) asks for confirmation, then leads to the room
of the item. The link at the top leads back to the screen the item was opened from,
and to its room otherwise. Members and managers
change the item; view-only members see it all and change nothing.

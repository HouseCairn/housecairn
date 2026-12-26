# Stock

The stock of a home, at `/h/<home id>/stock/`. **Stock** in the
navigation opens it; `/stock/` opens it directly, on the
[current home](my-home.md#the-current-home) when you belong to several. Under the title, one line says what the stock is. On a computer the page has two columns,
**To buy** on the left and **All stock** on the right; on a phone, **To buy** comes first. Each row
of **All stock** shows the name of the item, its current quantity with its unit and where it is
stored; a **To buy** label appears when the quantity has fallen to the threshold or below. A row
opens the [stock item](stock-item.md).

## To buy

- **To buy** opens the page. It lists what is to buy, with why: the item is **running low**
  (at or below its threshold), a task due within 30 days **needs** more than there is
  (*For “Change the filter”, 14 Jan*), or it was **added by hand**. Running low comes first,
  then what tasks need, then what was added by hand. Each row shows the room it belongs to, the quantity in stock, how many to get (*get 2*) and
  a field with a quantity to start from; **Bought** adds that quantity to the stock, which takes
  the item off the list. A banner says so with **Undo**, which takes the entry back by an exit
  of the same quantity (refused when the stock no longer holds it) and puts back the request by
  hand it had settled. Sending **Bought** twice (a double tap, a page left open) writes one
  entry and says the item was already added. Past the banner, a mistake is corrected by a
  movement on the [stock item](stock-item.md), as for any entry.
- **The count on Stock.** The **Stock** entry of the navigation (the bar of a phone and the column
  of a computer) shows how many items are to buy in the current home, and nothing when there are
  none; its name for a screen reader says it (*Stock, 3 to buy*). Everyone who can open the home
  sees it, view-only members included.
- **Share the list** shows the list as plain text, one line per item with the quantity to buy,
  and **Copy the list** puts it on the clipboard. Nothing leaves the application.
- **Something to restock** adds a stock item by its name, with a quantity: an item of that name
  (ignoring case) is put on the list, any other name makes the item. It is a list of stock
  items only, never a shopping list of free text. The section is hidden while you search or
  filter, and when the home has no stock item yet. View-only members see the list and none of the
  buttons.
## All stock and search

- **All stock**, below, is the list of every item; the **+** at the end of a row puts the item on
  To buy (hidden for an item already there). **Add a stock item** opens the [stock item form](stock-item-form.md). Only the
  name is required.
- The search field looks for the text anywhere in the name, in the manufacturer
  reference or in the name or reference of a supplier, ignoring case:
  `/h/<home id>/stock/?q=<text>`. It has a magnifier and no button: the list follows what
  you type. Without JavaScript, press Enter.
- Two tabs, **All** and **Running low**, switch between every item and the items at or below
  their threshold (the **Running low** tab only filters this list: the **To buy** section above is what the
  tasks and the hand add too): `/h/<home id>/stock/?low=1`. An item with no threshold is never low. The
  words searched stay when you change tab.

View-only members see the same list and none of the buttons that change it.

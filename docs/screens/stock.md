# Stock

The stock of a home, at `/h/<home id>/stock/`. It is the **Stock** tab of
**Rooms** in the navigation; `/stock/` opens it directly, on the
[current home](my-home.md#the-current-home) when you belong to several. Each row shows the name of the item, its current quantity with
its unit and where it is stored; a **To buy** label appears when the quantity has
fallen to the threshold or below. A row opens the [stock item](stock-item.md).

- **To buy** opens the page. It lists what is to buy, with why: the item is **running low**
  (at or below its threshold), a task due within 30 days **needs** more than there is
  (*For “Change the filter”, 14 Jan*), or it was **added by hand**. Running low comes first,
  then what tasks need, then what was added by hand. Each row shows the quantity in stock and
  a field with a quantity to start from; **Bought** adds that quantity to the stock, which takes
  the item off the list. A mistake is corrected by a movement on the
  [stock item](stock-item.md), as for any entry.
- **Something to restock** adds a stock item by its name, with a quantity: an item of that name
  (ignoring case) is put on the list, any other name makes the item. It is a list of stock
  items only, never a shopping list of free text. The section is hidden while you search or
  filter, and when the home has no stock item yet. View-only members see the list and none of the
  buttons.
- **All stock**, below, is the list of every item. **Add a stock item** opens the [stock item form](stock-item-form.md). Only the
  name is required.
- The search field looks for the text anywhere in the name, in the manufacturer
  reference or in the name or reference of a supplier, ignoring case:
  `/h/<home id>/stock/?q=<text>`. It has a magnifier and no button: the list follows what
  you type. Without JavaScript, press Enter.
- Two tabs, **All** and **To buy**, switch between every item and the items at or below
  their threshold (the tab only filters this list: the **To buy** section above is what the
  tasks and the hand add too): `/h/<home id>/stock/?low=1`. An item with no threshold is never low. The
  words searched stay when you change tab.

View-only members see the same list and none of the buttons that change it.

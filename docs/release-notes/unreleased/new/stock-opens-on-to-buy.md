---
orphan: true
nosearch: true
---

- **Stock opens on what to buy.** The [stock](../../../screens/stock.md) screen starts with a
  **To buy** section: the items at or below their threshold, those that a task due in the next
  30 days needs more of than you have, and those you add by hand with **Something to restock**
  or **Add to To buy**. **Bought** puts the quantity into the stock and takes the item off the
  list (**Undo** takes it back; sent twice, it writes once). **Share the list** gives it as
  text to copy, and the **+** of a row in **All stock** adds the item. [Today](../../../screens/today.md) says when a task due this week lacks stock. It is
  not a shopping list: only stock items can be added. The **Stock** entry of the navigation shows
  how many items are to buy. The API gives `wanted_quantity`, and the
  update runs one migration.

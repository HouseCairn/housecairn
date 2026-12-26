# Equipment

Every item of a home, all rooms together, at `/h/<home id>/items/`. It is the **Equipment**
tab of **Home** in the navigation, next to **Rooms**, and it is linked from the rooms page. The items are listed by
room, in the order of the rooms, then by name. Each row shows an icon, the name of the item, its room
and its brand, its next task and its manufacturer's warranty; a row opens the
[item](item.md).

- **Next** is the soonest open task of the item, a late one first, with its date; *No task to
  come* when it has none.
- An item that was retired, for instance because it was replaced, is not listed; its
  [sheet](item.md) stays reachable from the item that replaced it and from the search.
- The label of the warranty gives its end: *warranty until* while it runs, *warranty ended*
  once it is over. An item with no end of warranty has no label.
- The search field looks for the text in the name, the brand, the model and the serial
  number, ignoring case: `/h/<home id>/items/?q=<text>`. It has a magnifier and no button: the
  list follows what you type. Without JavaScript, press Enter.
- **Filters** holds **Room**, which keeps the items of one room:
  `/h/<home id>/items/?room=<room id>`; the button says **Filters (1)** once a room is chosen.
  The two filters add up, and the list follows the choice.

- **Add an item**, under the list, opens the [item form](item-form.md) with **Room** to
  choose: `/h/<home id>/items/new/`. When the list is filtered on a room, that room is
  already chosen: `/h/<home id>/items/new/?room=<room id>`. Once saved, the new item opens.
  A home with no room shows **Add a room** instead, since an item lives in a room.

Items can also be added from the page of their [room](room.md). View-only members see the
same list, without the button.

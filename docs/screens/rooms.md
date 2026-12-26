# Rooms

The rooms of a home, at `/h/<home id>/rooms/`. **Home** in the navigation
opens it directly (`/rooms/`); with several homes, on the
[current home](my-home.md#the-current-home). Each room is a tile: its name, its type, how
many items it holds, its state and its next task; a tile opens the [room](room.md). The tab **Equipment** lists
[every item of the home](equipment.md). Under the rooms, **Also in this home** links to the
equipment, to the [projects](projects.md) and to the [budget](budget.md); the navigation keeps
**Home** marked on all of them. The [stock](stock.md) has its own entry in the navigation.

The state of a tile comes from the open tasks of the room that have a date: **N overdue** in red
when one is past its date, **Soon** when the nearest falls within seven days, **Up to date** when
it is further away. A room with no dated task shows no state and no next task. **Next:** gives
the title and the date of the nearest one. Under the title, **N tasks overdue** counts the
arrears of the whole home; it is absent when there are none. Tasks of a retired item,
and tasks hidden until a later day, are not counted.

- **Add a room** opens the [room form](room-form.md). Only the name is
  required.
- **Change the order** shows an up and a down button per room instead of the
  links; **Done** goes back. The order is the one of the list, here and in the
  API.
- The search field looks for a name among the rooms and the items of the
  home. It has a magnifier and no button: what you type replaces the list of rooms, in
  place, with the rooms and the items found, listed apart, each linking to its page
  (`/h/<home id>/rooms/?q=<text>`); empty the field to get the list back. Without
  JavaScript, Enter opens the [search](search.md) page. The search ignores case and looks
  for the text anywhere in the name.

View-only members see the same list and none of the buttons that change it.

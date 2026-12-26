# Rooms

The rooms of a home, at `/h/<home id>/rooms/`. **Home** in the navigation
opens it directly (`/rooms/`); with several homes, on the
[current home](my-home.md#the-current-home). The title is the name of the home. Under it, a line says how many rooms there are
and how many tasks are overdue (*7 rooms · 1 overdue*, or *nothing overdue*). Four round buttons
switch between the views of the home: **Rooms**, **Equipment** (every item of the
[home](equipment.md)), **Projects** ([projects](projects.md)) and **Costs** ([costs](budget.md));
the navigation keeps **Home** marked on all of them, and the row of four heads each of the four pages, the open view marked. Each room is a tile: the icon of its type, its
name, its state and its next task; a tile opens the [room](room.md). On a computer the tiles fill
the width of the screen (five or six a row). The [stock](stock.md) has its own entry in the navigation.

## Tiles

The state of a tile comes from the open tasks of the room that have a date: **N overdue** in red
when one is past its date, **Soon** when the nearest falls within seven days, **Up to date** when
it is further away. A room with no dated task counts as up to date and says **Nothing planned**.
**Next:** gives the title and the date of the nearest one. Tasks of a retired item,
and tasks hidden until a later day, are not counted.

## Add, reorder, search

- **Add a room** opens the [room form](room-form.md). Only the name is
  required.
- **Change the order** shows an up and a down button per room instead of the
  links; **Done** goes back. The order is the one of the list, here and in the
  API.
- The search field, under the buttons, looks for a name among the rooms and the items of the
  home. It has a magnifier and no button: what you type replaces the list of rooms, in
  place, with the rooms and the items found, listed apart, each linking to its page
  (`/h/<home id>/rooms/?q=<text>`); empty the field to get the list back. Without
  JavaScript, Enter opens the [search](search.md) page. The search ignores case and looks
  for the text anywhere in the name.

View-only members see the same list and none of the buttons that change it.

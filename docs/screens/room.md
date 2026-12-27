# Room

One room, at `/h/<home id>/rooms/<room id>/`. The address stays the same when
the room is renamed or reordered, so it can be printed on a label.

## What the page shows

The title carries the icon of the type of room. The page shows what is to do first, then what
describes the room, then its photos. A block with nothing in it is not shown, and there is one
button on the page, **Add a task here**: the other actions that fill the room are under **More
actions**, a fold at the end of the left column. On a computer the page has two columns: the tasks,
the equipment and the photos on the left; the paint and coverings, the stock, the costs and the
description of the room on the right. On a phone the right column follows the left one. The
parts, in this order:

- **To do here**: the open tasks of the room, oldest date first, as on [To do](today.md) (the
  round **Done** button, the repetition), with **Add a task here**. Under the
  tasks, a band says **Part of the project:** and names each [project](project.md) that
  concerns the room and is still to do (going on, planned or an idea; the finished and the
  abandoned ones are left out), the ones going on first, with its planned amount; it opens the
  project;
- **Items** in the room (an item that was retired is not listed), when there are some;
- **Photos** of the room in one list, when there are some, see [Add a photo](photo-form.md). Each photo shows its category (**General**,
  **Behind the walls**, **Before the work**, **After the work** or **Other**), and the
  chips above the list keep one category (`?category=`). **Behind the walls** are the
  photos of pipes and cables taken before a wall was closed, to know where not to
  drill;
- **More actions**, a fold: **Add common tasks** (opens the [library of templates](task-templates.md)
  with this room already chosen), **Add an item**, **Add a photo**, **Edit paint and coverings**,
  **Edit the room**, **See the costs**, the [QR label](qr-label.md), **Report a problem** and
  **Prepare a claim file**;
- in the right column, **To buy for this room**: what the stock needs to buy for the room (listed
  on it, or fitting one of its items), with the quantity to get and **Bought** on each row, as on
  [Stock](stock.md); the stock that concerns the room, with its quantity and where it is kept, is
  in a fold under it;
- **Paint and coverings**, when something is noted: paint (colour, brand, reference, batch, and the tin left over
  with its quantity and place, from the [stock](stock.md)), floor and wall coverings and
  free notes. Nothing in it is required;
- **Costs of the room** (below);
- last, the **type** and the **notes** of the room.

## Delete a room

**Delete the room** (in the edit form) asks for confirmation. Deleting a room
also deletes its items and their photos; they disappear from every screen and
from the API.

**QR label** opens the [label](qr-label.md) of this room; **Make a QR label** makes it
when there is none, for members who may write. View-only members see the label and
print it. **Report a problem** opens the [report form](report-form.md) with the
**Where?** list already filled in with this room; every member sees it, view-only
members included. **Prepare a claim file** opens the [logbook](logbook.md#claim-file) on a claim
file for this room, its equipment and what was done there; every member sees it too, and the
example home has none.

The link at the top leads back to the screen the room was opened from, and to the
list of rooms otherwise. A task or an item added from this page comes back to it.

## Costs of the room

**Costs of the room**, in the right column (at the bottom on a phone), shows, when there is something to count, what is planned for the room this
year and what is used of it: its share of the projects counted this year, and the upkeep
of its tasks. **See the costs** opens the [costs of the room](budget-rooms.md#budget-of-one-room),
whose link at the top comes back here.

Members and managers change the room; view-only members see it all and change
nothing. An address that does not exist, or that belongs to a home you are not
a member of, answers the same "Page not found".

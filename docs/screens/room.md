# Room

One room, at `/h/<home id>/rooms/<room id>/`. The address stays the same when
the room is renamed or reordered, so it can be printed on a label.

The title carries the icon of the type of room. The page shows what is to do first, then what
describes the room, then its photos. A block with nothing in it is not shown; members and
managers still see the actions that fill it. On a computer the page has two columns: the tasks,
the equipment and the photos on the left; the paint and coverings, the stock, the costs and the
description of the room on the right. On a phone the right column follows the left one. The
parts, in this order:

- **To do here**: the open tasks of the room, oldest date first, as on [To do](today.md) (the
  round **Done** button, the repetition), with **Add a task** and **Add common tasks**, which
  opens the [library of templates](task-templates.md) with this room already chosen. Under the
  tasks, a band says **Part of the project:** and names each [project](project.md) that
  concerns the room and is still to do (going on, planned or an idea; the finished and the
  abandoned ones are left out), the ones going on first, with its planned amount; it opens the
  project;
- **Items** in the room, with **Add an item** (an item that was retired is not listed);
- **Photos** of the room in one list, with **Add a photo**, see
  [Add a photo](photo-form.md). Each photo shows its category (**General**,
  **Behind the walls**, **Before the work**, **After the work** or **Other**), and the
  chips above the list keep one category (`?category=`). **Behind the walls** are the
  photos of pipes and cables taken before a wall was closed, to know where not to
  drill;
- in the right column, the **stock** that concerns the room: the items listed on it, those
  compatible with one of its items and its paint left over, with their quantity, where they are
  kept and a **To buy** label;
- **Paint and coverings**: paint (colour, brand, reference, batch, and the tin left over
  with its quantity and place, from the [stock](stock.md)), floor and wall coverings and
  free notes, with **Edit paint and coverings**. Nothing in it is required;
- **Costs of the room** (below);
- last, the **type** and the **notes** of the room, then one row of actions, each button as wide
  as its text and the row going on to a second line when it must: **Edit the room**, the
  [QR label](qr-label.md), **Report a problem** and **Prepare a claim file**.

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

**Costs of the room**, in the right column (at the bottom on a phone), shows what is planned for the room this
year and what is used of it: its share of the projects counted this year, and the upkeep
of its tasks. **See the costs** opens the [costs of the room](budget-rooms.md#budget-of-one-room),
whose link at the top comes back here.

Members and managers change the room; view-only members see it all and change
nothing. An address that does not exist, or that belongs to a home you are not
a member of, answers the same "Page not found".

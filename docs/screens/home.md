# Home

The page of one home, at `/h/<home id>/`: its name, your role in it, its
currency and its hemisphere. Its address stays the same as long as the home exists. The tabs above
the page switch between **Home settings**, **Household and roles** (its members) and,
for managers, the **Activity log**; they are the same on those three pages.

When the home requires signing in through a provider and your session did not,
the page asks you to continue with that provider instead.

An example home, the one that the guide makes ([ADR 0084](../adr/0084-interactive-guide-and-example-home.md)),
opens like another home but never leaves the instance: it has no **Export all data**, no QR labels,
no invitations and no calendar feed, it is not in the list of your homes of the connected apps, and
nobody but you sees it ([Export and deletion](../administration/data.md#the-example-home)).
Its name carries the mark **Example**, and every page of the example home starts with a banner
**Example home**, with **Back to the guide** and **Delete the example home**: one press shows the
question in place of the button, with **Delete** and **Cancel**, on the same page, with no name
to type and no export ([Delete the example home](guide.md#delete-the-example-home)). The bottom
of its page has no **Archive this home** nor **Delete this home**.

## The sheet of the home

The page of the home is its sheet. After its currency and hemisphere it lists what you said
about it, and nothing it does not know: the type of home, the year built, the floor area, the
heating, the hot water, the sewage, a swimming pool. **Details of the home** under **Settings**
([page](home-details.md)) opens the form, for managers and members.

Blocks come in a fixed order, and a block with nothing in it is not shown to a person who may
only read:

1. **Suggested tasks**, for managers and members: what the answers imply. *You heat with pellets:
   3 tasks*, with **Add**, which makes the item in its room and its dated tasks, as the
   [first use](new-home.md) does. A suggestion leaves the list once the home has that equipment.
   A heating by electricity, a flat or no answer suggests nothing.
2. **In an emergency**: where the water, the gas and the power are cut off, and the notes, when
   they were filled in.
3. **Diagnostics**: the property diagnostics with the day each runs out
   ([page](home-diagnostics.md)).
4. **Papers**, in the section below.

### Papers of the home

**Papers** lists the files kept with the home itself, not with a task or a piece of equipment:
a diagnostic report, a deed. **Add a paper** is for managers and members, and works as for a
[piece of equipment](task-files.md). A view-only member sees the list, and the block is absent
when it is empty.

## Name, currency and hemisphere

Managers and members open **Name, currency and hemisphere** (`/h/<home id>/edit/`) to change
them. The hemisphere, **Northern** by default, decides what spring, summer, autumn and
winter mean for the [tasks](task-form.md): it is never guessed from a place.
Changing it moves the window of the tasks that use a predefined season. View-only members
do not see the row.

Under **Settings**, three rows lead to the [QR labels](qr-labels.md), to the
[reports](reports.md) of the home and to its [logbook as a PDF](logbook.md); the second shows
how many reports wait when you may write. Every member sees the third, view-only members
included; the example home has none.

## Archive a home

Managers see **Archive this home** above **Delete this home**, in the **More actions** fold at the end of the page. A page asks for a confirmation
first. An archived home is not deleted: it is **listed apart** on
[My homes](homes.md), under **Archived**; it leaves [To do](today.md), the
[calendar](../guides/calendar.md) and the home selector; it **sends no reminder** and no
alert of a new report; and its [calendar feeds](../guides/calendar.md) keep their address
but hold no event, and it gets no new feed. Opening it from the list shows its page, marked
**Archived**, and every page of the home still opens, **read only**: each starts with the banner
**Archived home: read only**, and the buttons that change something are gone, for every member,
managers included. Nobody adds, edits, completes or reports anything in it, from the screens, the
API, Home Assistant or the mobile app, until a manager brings it back. What stays possible:
**Export all data**, **Delete this home**, leaving the home, and, on
[Household and roles](household.md), removing a member and revoking an invitation (inviting and
changing roles wait until the home is back).

On an archived home, managers see **Bring this home back** instead, on its page and in the banner
of each of its pages: after a confirmation the
home is listed again and its reminders resume. Only managers archive or bring back a home,
as only they delete it. Both actions are recorded in the [audit log](audit.md). After
either, you go back to where you came from.

## Tables for a spreadsheet

Every member sees the fold **Tables for a spreadsheet**, closed until opened, with: the rooms, items,
tasks, history of the tasks, stock, contractors and reports, each as a CSV file
to open in a spreadsheet (see [Export and deletion](../administration/data.md)).
Managers and members also find **Import tables** at the end of the list, which adds
rooms, items, tasks, stock and contractors from CSV files ([Import tables](home-import.md)).

## Your data

Managers see two more actions at the bottom of the page.

- **Export all data** downloads one archive with everything of the home, in an
  open format (see [Export and deletion](../administration/data.md)). The
  export is recorded in the [audit log](audit.md). For a home with many files,
  the archive is made in the background: a page says when it is ready and
  offers **Download the archive**, at most three times within a day.
- **Delete this home** removes the home and everything in it, for good, for
  every member. The page asks you to type the exact name of the home, and
  offers the export first. There is no way back.

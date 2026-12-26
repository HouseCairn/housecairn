# Add

What can be added to a home, at `/h/<home id>/add/`. The **+** in the middle of the
navigation bar opens it. With JavaScript it is a sheet over the page you are on; without, or
with a click that opens a link in a new tab, it is this page. The entries are the same.

Each entry opens a form that has its own page:

- **A task** opens the [task form](task-form.md).
- **A problem to report** opens the [report form](report-form.md).
- **A piece of equipment** opens the [item form](item-form.md); the room is a choice of the form.
- **A project** opens the [project form](project-form.md).
- **Something to restock** opens the [stock item form](stock-item-form.md).

The home is the one in the address of the page you were on, else the
[current home](my-home.md#the-current-home). A form opened from the sheet of the root of a section
(To do, Home, Stock) comes back to that page once it is sent; opened from any other page
(a sheet, a form, this page), the new record opens instead.

The sheet lists what your [role](household.md) allows. A **Manager** or a **Member** sees the
five entries. **View only** sees **A problem to report** alone. Without a home to open there is
no **+**. An [archived home](home.md) has none either.

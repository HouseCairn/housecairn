# Budget

The budget of a home, at `/h/<home id>/budget/`. It is linked from [Home](rooms.md), under the rooms, and **Home** stays marked in the
navigation, with its tabs **Summary**, **Rooms**, **Projects** and **Upkeep**. `/budget/` goes straight to the budget of the
[current home](my-home.md#the-current-home), without asking which home.

The page is figures only: nothing on it changes your data, so everyone who can open the home
reads it, view-only members included. How the figures are worked out is in the
[budget guide](../guides/budget.md).

- **Year** picks the year of the figures: the page follows the choice, with no button (without
  JavaScript, a **Show** button appears). **Download as CSV** gives the same figures as a
  file, for the year shown.
- **The yearly budget** is two figures and a gauge: what is set aside (the
  **yearly budget**, or **Planned** when none is set) and what is **Left** (planned less the
  higher of committed and paid). Next to the gauge, a sentence says the share committed or
  paid in percent; past the limit it says **Over by ...** and *over budget*, so colour is
  never the only signal. **Details of the year** (closed by default) holds the rest: planned
  against the yearly budget, what is left to plan, what is paid, projects and upkeep apart. **Set
  the yearly budget** (managers and members) leads to the projects screen.
- **By nature** splits the year into materials, labour, rental and other. The stock a task
  took when it was done, at its unit prices of that day, counts under *Materials*. A task
  done with nothing typed has paid what it planned when it was marked done: its labour budget
  under *Labour*, its material budget under *Materials* (unless its stock items work the
  materials out, which are then counted once, as stock). A cost typed replaces that plan, and
  is shared between *Materials* and *Labour* as the estimate of the task is, so it stands
  against its own plan; with no estimate, it counts under *Other*
  ([ADR 0090](../adr/0090-real-cost-counts-the-stock-used.md),
  [ADR 0091](../adr/0091-a-task-done-with-nothing-typed-pays-its-plan.md)).
- **By year** lists every year that has a figure, with its yearly budget.
- **Last 12 months** is the upkeep done since the same day last year. Payments on projects
  carry no date, so they are not in it.

**How it is counted**, at the foot of the page and closed by default, holds the rules above in
short: what *Left* is, what goes under each nature, and why payments on projects are not in
the last 12 months. Each tab of the budget has its own, with a link to its page of this
documentation.

Every row says where the budget stands in words (**... left**, **On budget** or **Over budget
by ...**) and shows a gauge with its percentage: colour is never the only signal.
The other tabs of the budget are [by room](budget-rooms.md), [by project](budget-projects.md)
and [by task](budget-tasks.md). A row of those tables opens its room, project or task, from
anywhere on the row.

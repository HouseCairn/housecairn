# Costs

The costs of a home, at `/h/<home id>/budget/`. They are linked from [Home](rooms.md), under the rooms, and **Home** stays marked in the
navigation. `/budget/` goes straight to the costs of the
[current home](my-home.md#the-current-home), without asking which home.

The page is figures only: nothing on it changes your data, so everyone who can open the home
reads it, view-only members included. How the figures are worked out is in the
[budget guide](../guides/budget.md).

## Year and figures

- **Year** picks the year of the figures: the page follows the choice, with no button (without
  JavaScript, a **Show** button appears). **Download as CSV**, a plain link at the end of the page,
  gives the same figures as a file, for the year shown, with every nature.
- **The sentence under the figures** gives the year in one line: what the upkeep plans, what is
  committed or paid on projects, what is paid.
## The yearly budget

- **The yearly budget** is two figures and a gauge: what is set aside (the
  **yearly budget**, or **Planned** when none is set) and what is **Left**: the amount set
  aside less what is committed or paid, line by line, projects and upkeep together. This is the
  only meaning of **Left** in the application: the [projects](projects.md) screen shows the same figure. Next to the gauge, a sentence says the share committed or
  paid in percent; past the limit it says **Over by ...** and *over budget*, so colour is
  never the only signal. **Details of the year** (closed by default) holds the rest: planned
  against the yearly budget, what is left to plan, what is paid, projects and upkeep apart. **Set
  the yearly budget** (managers and members) leads to the projects screen.
## By nature

- **By nature** splits the year into materials, labour, rental and other, and lists only the
  natures that have a figure. The stock a task
  took when it was done, at its unit prices of that day, counts under *Materials*. A task
  done with nothing typed has paid what it planned when it was marked done: its labour budget
  under *Labour*, its material budget under *Materials* (unless its stock items work the
  materials out, which are then counted once, as stock). A cost typed replaces that plan, and
  is shared between *Materials* and *Labour* as the estimate of the task is, so it stands
  against its own plan; with no estimate, it counts under *Other*
  ([ADR 0090](../adr/0090-real-cost-counts-the-stock-used.md),
  [ADR 0091](../adr/0091-a-task-done-with-nothing-typed-pays-its-plan.md)).
## Where it goes

- **Where it goes** has three folded blocks, **By room**, **By project** and **Upkeep**, each a
  short list with what is planned and paid and where it stands in words, and a button that opens
  the full table: [by room](budget-rooms.md), [by project](budget-projects.md) and
  [by task](budget-tasks.md). A block with nothing to say is not shown.
- **By year** appears when a second year has a figure, with its yearly budget.
- **Last 12 months** is the upkeep done since the same day last year; it appears once something
  was done. Payments on projects carry no date, so they are not in it.

A year with nothing to count says so in one sentence, and offers **Add a project** and **Set the yearly
budget** to those who may write; nothing else is shown.

## How it is counted

**How it is counted**, at the foot of the page and closed by default, holds the rules above in
short: what *Left* is, what goes under each nature, and why payments on projects are not in
the last 12 months. Each full table has its own, with a link to its page of this
documentation.

On a phone a row of a table is a card: its name, then its figures two by two, the gauge under the
figure it goes with; from the width of a computer it is a table, and the pages of tables and the
**Where it goes** blocks use the width of the screen. Every row says where the costs stand in words (**... left**, **On budget** or **Over budget
by ...**) and a gauge shows its percentage: colour is never the only signal. A row of the
full tables opens its room, project or task, from anywhere on the row, and their back link
leads to this page.

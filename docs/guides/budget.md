# Budget

The budget answers "how much, where, and are we within it" for the year, from what you
already enter: the budget lines and quotes of [projects](projects.md), and the estimate and
real cost of [tasks](tasks-and-recurrence.md). Nothing new is typed for it, and nothing is
stored: the figures are worked out each time you open a page. Open **Tasks**, then
**Budget**. Typing an amount is explained in [Entering an amount](amounts.md).

## What you enter

- On a **task**, a labour budget and a material budget: what it costs each time. They are in
  the form of the task, under **Time and budget**.
- When the task is **done**, its real cost, in **Details** of what was done. The page of the
  task shows its **Cost**: the estimate, what it comes to in a year and what was paid so far.
- On a **project**, budget lines with a planned and a paid amount, and quotes accepted on
  them.

### The stock in the cost of a task

When a task lists stock items with a [unit price](stock.md#give-an-item-a-unit-price), its
materials are **calculated**: for each item, its quantity times its unit price, each time the
task is done, and over the year as often as it repeats. There is then no material budget to
type: the form shows the amount calculated in its place, and a material budget typed before
is kept but not counted. Without a priced stock item, the material budget you type counts.
For example, descaling the espresso machine every 3 months with one filter at 7.90 plans
7.90 each time and 31.60 a year.

On the page of the task, **Cost** puts what is **Planned** (the estimate each time, the
materials from the stock, the cost a year) apart from what is **Real** (paid so far); the
budget of the upkeep says *materials from the stock* under the estimate. An item with no unit
price counts for nothing, and the screen says how many: "2 stock items without a price are
not counted". It is a plan, like the rest of the estimate. What was really spent is the
**real cost** of each time the task is done: the stock it took, each item at its unit price on
the day it was taken, plus what you type for the rest (labour, purchases outside the stock).
With two stock items worth 151.00 in all, the task costs 151.00 done without typing anything,
and 191.00 with 40.00 of labour typed. A unit price changed later does not change what was
spent ([ADR 0090](../adr/0090-real-cost-counts-the-stock-used.md)). With nothing typed, the
task has paid what it planned when it was marked done: with 80.00 of labour planned on top of
that stock, it costs 231.00. A material budget typed counts the same way, unless stock items
with a unit price work the materials out: then the stock is the materials, counted once. Type
the amount really paid in **Details** when it differs, 0 included; a budget changed later
does not change a time already done
([ADR 0091](../adr/0091-a-task-done-with-nothing-typed-pays-its-plan.md)).

### A task in a project

A task that is in a project counts in the project, never in the upkeep, so that it is in
one place only. The project plans its budget lines, and what its tasks plan beyond them,
nature by nature: the material budget and the stock items of its tasks are materials, their
labour budget is labour. Each time a task is done or open counts once, whatever its date. A
line of a nature covers the tasks of that nature: what they plan above it is added, what it
already holds is not added again. A rental or other line covers no task.

For example, a project "Redo the bathroom" with no line and two tasks estimated at 200 and 66
plans 266. Add a labour line of 500 for a 300 task: the project plans 500, not 800. With a
labour line of 100 and a labour task of 250, it plans 250, the 100 of the line and 150 more
from the task. A quote accepted on the line stays committed on it. **Budget by project**
shows, for each project, **Planned by its tasks**: what its tasks plan in all. An abandoned
project plans nothing, from its lines or its tasks. What a project paid is what its budget
lines say: a task of a project done with nothing typed does not count its plan as paid, which
would count it a second time.

## Planned, committed, paid, left

*Planned* is what you plan to spend. *Committed* is what accepted quotes promise. *Paid* is
what was paid. *Left* is planned less the higher of committed and paid, line by line:
**... left**, **On budget** or **Over budget by ...**. In the projects, a gauge with its
percentage sits next to *Left*; colour is never the only signal. The budget of the upkeep
shows no *Committed*: a task has no quote, so nothing is committed on it; its gauge is next
to *Paid* and says **% paid**.

## Example: painting the living room

A project "Paint the living room" has two lines, paint 300 and labour 500, so 800 planned.
You ask two painters; you accept the one at 620 on the labour line, and you pay 350 for the
paint. The higher of committed and paid is 350 + 620 = 970 and what is left is 800 - 970 = -170: **Over budget by €170.00**, on the budget of the room, on the project and in the totals of the year. A task of
upkeep in the same room, "Wash the walls", estimated at 50 and done for 80, leaves -30
in the room and shows in the upkeep, so the room reads 850 planned and 1050 committed or paid, -200 left.

## By room, by project, by task

- **By room**: projects (shared evenly between the rooms they name, in whole cents) and the
  upkeep of the room's tasks.
- **By project**: each project once, in **the year it starts**, whole, even if the work runs
  into the next year, with its budget lines and what its tasks plan beyond them. A year is chosen by the earliest date of its tasks and accepted quotes;
  with none, the year it was created. An abandoned project plans nothing any more; what was
  paid on it shows as spent without a plan.
- **By task**: the tasks that are in no project. The **cost a year** follows the repetition:
  a task every 3 years costs a third of its estimate a year, every 6 months twice, a weekly
  task 52 times, rounded once to the cent. A task that does not repeat has none, and a task
  that repeats by use, when there is one, will not be annualised either.

For a year, **Planned** counts what the task did that year (each time done, at its estimate),
the occurrence that is open, and the times its repetition will still bring before 31
December. A task every month at 25, read in February after a first time in January, plans 12
times 25 for the year, not only the two rows that exist. A year that is over counts only what
happened: an occurrence still open that fell due in it counts in the current year, as the
calendar shows it late. An open task with no date is still to do: it counts in the current
year, once, and in no other year. A year to come counts the whole repetition, however far it is, and a
task that counts from the last time is followed from its open date, as the calendar does.
The plan of a year can differ by one time from the cost a year, since a weekly task falls 52
or 53 times in a year and a daily one 365 or 366. Nothing is written: these times are worked
out when you read the page.

A task done with no cost typed counts at its estimate in the plan and as nothing paid, and is
flagged, so that what is left does not look better than it is.

## The yearly budget, years and the last 12 months

The top of the costs page is a sentence for the year, then two figures and a gauge: what is set aside for the year (the
yearly budget, or the plans when none is set) and what is **left** (planned less the higher of
committed and paid, line by line, projects and upkeep together), with the share committed or
paid in words next to the gauge. When it passes what is set aside, the figure says **Over by**
and the gauge says *over budget*. The other figures (the plans against the yearly budget, what is
paid, projects and upkeep apart) are under **Details of the year**. The page also splits the year by nature (materials, labour, rental, other; the real cost of a
task is shared between materials and labour as its estimate is, or counts under Other if it
has no estimate). Natures with no figure are left out. **By year** appears once a second year has a figure.
**Last 12 months** is the upkeep done since the same day last year; payments on projects have
no date and are not in it. The yearly budget is set from **Projects**, which shows the same **Left**.

## Several homes and currencies

**Budget**, linked from **Home** in the navigation, opens the budget of the current home. The API adds your homes up
by currency; amounts in different currencies are never converted.

## Files and scripts

Every page has **Download as CSV**: UTF-8, a comma, amounts with a dot. A text that would
start a formula in a spreadsheet (`=`, `+`, `-`, `@`) is written with a leading quote so that
it stays text. The same figures are in the [API](../api/index.md). View-only members read
everything; nothing here changes data.

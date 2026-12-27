# Budget

The budget tells you how much you plan to spend this year, where, and whether you are within
it. It uses what you already enter: the budget lines and quotes of [projects](projects.md), and
the estimate and real cost of [tasks](tasks-and-recurrence.md). You type nothing new for it.
The figures are worked out each time you open the page. Open **Home**, then **Costs**. How to
type an amount is in [Entering an amount](amounts.md).

## What you enter

- On a **task**, a labour budget and a materials budget: what it costs each time. They are in
  the form of the task, under **Time and budget**.
- When the task is **done**, its real cost, in **Details** of what was done. The page of the
  task shows its **Cost**: the estimate, what it comes to in a year and what was paid so far.
- On a **project**, budget lines with a planned and a paid amount, and quotes accepted on
  them.

### The stock in the cost of a task

Some tasks list stock items that have a [unit price](stock.md#give-an-item-a-unit-price). Their
materials are then **calculated**: for each item, its quantity times its unit price. The form
shows that amount in place of the materials budget. A materials budget typed before is kept,
but not counted. Without a priced stock item, the materials budget you type counts.

For example, you descale the espresso machine every 3 months with one filter at 7.90. That
plans 7.90 each time and 31.60 a year.

On the page of the task, **Cost** keeps what is **Planned** apart from what is **Real**
(paid so far). An item with no unit price counts for nothing. The screen says how many:
"2 stock items without a price are not counted".

The real cost of a task is what each time it was done really cost:

- the stock it took, each item at its unit price on the day it was taken;
- plus what you type for the rest, such as labour or a purchase outside the stock.

With two stock items worth 151.00, the task costs 151.00 done without typing anything. It
costs 191.00 with 40.00 of labour typed. A unit price changed later does not change what was
spent.

If you type nothing, the task has paid what it planned. With 80.00 of labour planned on top of
that stock, it costs 231.00. If the real amount differs, type it in **Details**, 0 included.
A budget changed later does not change a time already done.

### A task in a project

A task in a project counts in the project, never in the upkeep. It is counted in one place
only. The project plans its budget lines, plus what its tasks plan beyond them, kind of cost by
kind of cost. The materials budget and the stock items of its tasks are materials. Their
labour budget is labour. Each time a task is done or open counts once, whatever its date.

A line covers the tasks of its own kind of cost. What they plan above the line is added. What
the line already holds is not added again. A rental line or an other line covers no task.

For example, the project "Redo the bathroom" has no line and two tasks estimated at 200 and
66. It plans 266.

- Add a labour line of 500 for a task of 300: the project plans 500, not 800.
- With a labour line of 100 and a labour task of 250, it plans 250: the 100 of the line and
  150 more from the task.
- A quote accepted on the line stays committed on it.

**Costs by project** shows **Planned by its tasks** for each project: what its tasks plan in
all. An abandoned project plans nothing, from its lines or its tasks. What a project paid is
what its budget lines say. A task of the project done with nothing typed does not count its
plan as paid. That would count it twice.

## Planned, committed, paid, left

- **Planned** is what you plan to spend.
- **Committed** is what accepted quotes promise.
- **Paid** is what was paid.
- **Left** is planned less the higher of committed and paid, line by line.

The page says it in words: **... left**, **On budget** or **Over budget by ...**. In the
projects, a gauge with its percentage sits next to **Left**. Colour is never the only signal.

The upkeep shows no **Committed**: a task has no quote. Its gauge is next to **Paid** and says
**% paid**.

## Example: painting the living room

The project "Paint the living room" has two lines: paint 300 and labour 500. That is 800
planned. You ask two painters and accept the one at 620 on the labour line. You pay 350 for
the paint.

- The higher of committed and paid is 350 + 620 = 970.
- What is left is 800 - 970 = -170: **Over budget by €170.00**.
- The same shows for the room, for the project and in the totals of the year.

A task of upkeep in the same room, "Wash the walls", is estimated at 50 and done for 80. It
leaves -30 in the room and shows in the upkeep. The room then reads 850 planned and 1050
committed or paid, so -200 left.

## By room, by project, by task

- **By room**: the projects, shared evenly between the rooms they name, and the upkeep of the
  room's tasks.
- **By project**: each project once, whole, in the year it starts, even if the work runs into
  the next year. Its year is that of the earliest date of its tasks and accepted quotes. With
  none, it is the year it was created. An abandoned project plans nothing. What was paid on it
  shows as spent without a plan.
- **By task**: the tasks that are in no project. The **Cost a year** follows the repetition.
  A task every 3 years costs a third of its estimate a year. Every 6 months it costs twice.
  A weekly task costs 52 times. A task that does not repeat on the calendar, or that repeats
  by use, has no cost a year.

For a year, **Planned** adds three things:

- what the task did that year, each time done at its estimate;
- the time that is still open;
- the times its repetition will still bring before 31 December.

A task every month at 25, read in February after a first time in January, plans 12 times 25
for the year. It does not plan only the two times that exist.

A year that is over counts only what happened. A time still open that fell due in it counts in
the current year, as the calendar shows it late. An open task with no date counts once, in the
current year only. A year to come counts the whole repetition, however far it is.

The plan of a year can differ by one time from the cost a year. A weekly task falls 52 or 53
times in a year, and a daily one 365 or 366.

A task done with no cost typed counts at its estimate in the plan and as nothing paid. It is
flagged, so that what is left does not look better than it is.

## The yearly budget and the last 12 months

The top of the costs page gives a sentence for the year, then two figures and a gauge.

- What is set aside for the year: the yearly budget, or the plans when none is set.
- What is **left**: planned less the higher of committed and paid, line by line, projects and
  upkeep together.

Next to the gauge, the share committed or paid is written in words. When it passes what is set
aside, the figure says **Over by** and the gauge says *over budget*. The other figures are
under **Details of the year**: the plans against the yearly budget, and what is paid, projects
and upkeep apart.

The page also splits the year by kind of cost: materials, labour, rental and other. The real
cost of a task is shared between materials and labour as its estimate is. With no estimate,
it counts under Other. Kinds with no figure are left out.

**By year** appears once a second year has a figure. **Last 12 months** is the upkeep done
since the same day last year. Payments on projects have no date, so they are not in it. You
set the yearly budget from **Projects**, which shows the same **Left**.

## Several homes and currencies

**Costs**, in **Home**, opens the costs of the current home. Amounts in different currencies
are never converted.

## Take the figures into a spreadsheet

Every page has **Download as CSV**: UTF-8, a comma between columns, and a dot in amounts. A
text that would start a formula in a spreadsheet (`=`, `+`, `-`, `@`) gets a leading quote, so
that it stays text. Members with View only read everything. Nothing on these pages changes your
data.

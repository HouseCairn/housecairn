# Budget of the upkeep

`/h/<home id>/budget/tasks/`, with `?year=` for the year and `?export=csv` for a file.

The tasks that are in no project (a task of a project counts in its project) and have an
estimate (labour plus materials, each time,
the stock items of the task at their unit price included) or a cost. Under the estimate, **of
which stock** gives the part that comes from the stock, and the number of stock items
without a unit price, which count for nothing. **Cost a year** is the estimate times how often the task comes back: a task every 3
years costs a third of its estimate a year, every 6 months twice. A task that does not
repeat on the calendar has none. For the year picked, **Planned** counts the occurrences done
in it, the one open and the times the repetition will still bring before 31 December (a
year that is over counts only what happened; an open task with no date counts in the current
year); **Paid** is the real cost of those done: the stock each took, at its unit prices of
the day it was taken, plus the cost typed for the rest, or with nothing typed what the task
planned when it was marked done
([ADR 0090](../adr/0090-real-cost-counts-the-stock-used.md),
[ADR 0091](../adr/0091-a-task-done-with-nothing-typed-pays-its-plan.md)). A task done with
no cost typed, no budget planned and no stock of value taken is counted in the plan with
nothing paid, and flagged **done without a cost**, so the gap does not look better than it
is. **Paid in all** is every cost, any year; the file adds **Of which stock used** and **Of
which planned, with nothing typed**. The table shows
**Planned**, **Paid** with the gauge, and where it stands in words, but no **Committed** and no
**Used**: a task has no quote, so nothing is committed on it, and what it used is what it
paid. The gauge reads the share of the planned amount paid (**80 % paid**). The projects and
the rooms keep both columns. Tasks without
an estimate or a cost are not listed; the page counts them. **How it is counted**, under the
table and closed by default, holds these rules in short. With no task to list, the page says
so and offers **Add a task** (owners and members). A row opens the task, whose page
has a **Cost** block, and the page of what was done (**Details**) shows the estimate next to
the field for the real cost.

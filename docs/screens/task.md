# Task

One task, at `/h/<home id>/tasks/<task id>/`. The address never changes.

The link at the top leads back to the screen the task was opened from, and names it:
an item, a room, a contractor. Opened from nowhere known, it leads to the
task list.

## Done, postpone, skip

**The top card** starts with the room and the item (both link to their page, joined by ›) and
the person it is assigned to, then the title, then the state of the occurrence to do now (late,
today, the date, postponed), the priority and how the task repeats. **Done** takes the whole
width, with **Postpone** and **Skip this time** side by side under it; **I take care of it**,
**Appointment** and **Edit the task** are under **More actions**, a fold. On a computer a second
column holds **When**, the cost and the **History**. Its buttons:

- **Done**: done today; a repeating task comes back at its next date. The stock items of **What you need** are taken from the stock; if it held less,
  the task is done anyway and a message says what was missing. A banner offers
  **Undo**, which brings back the occurrence, removes the one that was created and puts
  the stock back.
- **Postpone** asks for a new date, which cannot be in the past. The occurrence
  keeps the status *postponed* and the page shows the date it was moved from. A banner offers
  **Undo**, which puts the date back as it was; it is refused once the task has been moved again
  or closed since.
- **Skip this time** closes the occurrence without doing it; the next one is
  created as for **Done**, and **Undo** is offered too.
- **I take care of it** marks the time as yours: the page says who takes care of it and the row on
  **To do** carries *"<person> is on it"*. **Let go** frees it again, for you or for another member
  who may write. One person at a time; the next time starts free
  ([ADR 0110](../adr/0110-household-and-contractors.md)).
- **Appointment**, for a task that names a contractor, records the day they come (not in the
  past; empty takes it back). It replaces the date on the row, unless the time is late. From
  six weeks before its date, a task of a contractor with no appointment says *To book with
  <contractor>* in **When**, and one message is sent for it.
- **Edit the task** opens the [task form](task-form.md).

When a task done once has been closed, the card shows its outcome and **Undo**
reopens it.

A task that belongs to a [project](project.md) shows **Part of the project**, a link to it, as a
band under the card, with **Take out** for members who may write.

The sections follow one order: what is to do (the card, the **Reported problem**, **What you
need**), then what describes the task (**How to do it**, **Details**), then its photos and
files; on a computer the right column holds **When**, the cost and the **History**, and on a
phone they follow. A section with nothing in it is not shown, to anyone: members who may write
find what fills it in the fold of the card (**Add photos or files**) or of **What you need**
(**Add what you need**).

## Reported problem

**Reported problem** appears when the task was made from a report ([Make it a
task](report.md)). For each report, the most recent first, it gives the date and who
reported, the text of the report, which opens the [report](report.md), and its photo as a
thumbnail that opens the photo full size. A report without a photo has the same block
without the thumbnail. The photo is served by the same protected address as on the report:
a member of the home sees it, nobody else does. Members who may write see every report the
task was made from; a view-only member sees their own only. The section is absent for a
task that does not come from a report.

## When and how to do it

**When** gives the rule of repetition, the date, the appointment, the masking delay and the next
three dates, were each occurrence done on time. For a task by use only, it also gives the use
since last time against the threshold ("312 hours of 500 hours", **Reached** once there), the last
reading and its date, and, to a member who may write, a **Counter** field with **Save the
reading** ([ADR 0113](../adr/0113-tasks-that-come-back-by-use.md)). The sheet of a time done of
such a task asks for the counter when it was done, until a reading comes in for the next time. **How to do it** shows the
procedure written in Markdown: the text is shown as written (HTML is not
interpreted), links to web pages are kept, images are never loaded.
**Details** lists the estimated duration, the budgets, the contractor (with its verdict, if
it has one) and the notes. **Photos and files** are the papers of the task, described on the [papers page](task-files.md); the proof of a time done is shown under that time in the history.

**Photos of the item** (or **of the room**, when the task has no item) shows, read only, the
first six photos of the item or room the task is linked to, with a link to its sheet where
they are managed; the section is absent when there is none. Photos of another home are
never shown.

## What you need

**What you need** lists the stock items the task needs (*1 × Ventilation filter*), what is in
stock, the unit price of the stock item when it has one, and a label when it is not enough, with
**Bought** on the line when the home lacks it (the quantity comes into the stock, as on
[Stock](stock.md), and you stay on the page). **Change what you need**, a fold, holds the
changes: **Remove** takes one off, the quantity field changes it and **Add the stock item** adds
one. On a phone the quantity field moves
under the name, which keeps its full width. The choice of the stock item in the add form
starts on a dash.

## History and cost

**History** lists the occurrences done or skipped, the most recent first, with the
real cost (*of which stock used* when the closing took stock of value, *as planned, nothing
typed* when it counts the plan) and the note. The real cost is the stock the closing took, each
item at its unit price on the day it was taken, plus the rest: the amount typed, or, with
nothing typed, what the task planned when it was marked done, its labour budget and its
material budget (the material budget only when no stock item with a unit price works the
materials out, so that they are not counted twice). A price or a budget changed later does not
change it ([ADR 0090](../adr/0090-real-cost-counts-the-stock-used.md),
[ADR 0091](../adr/0091-a-task-done-with-nothing-typed-pays-its-plan.md)). A task with 80.00 of
labour and stock worth 151.00 costs 231.00 done with nothing typed. **Details** on a row opens
a form to fill in or correct what is known of that time: the date it was done (not in the
future), the cost, a note and, for each stock item the closing took, the quantity really used
(the stock follows, and so does its value). The form shows what is counted already: **Stock
used: 151.00** and **Labour planned: 80.00**, for example. When the closing took stock, the
cost field is **Other costs (labour, purchases outside the stock)**: what is typed there is
added to the stock, which is not typed again. An amount typed, 0 included, replaces the planned
amounts; an empty field counts them. A stock item taken without a unit price counts for
nothing, and the form says how many.
Changing the date does not move the occurrence created after it.
Once the next occurrence has been changed (postponed, noted, given a photo or done),
**Undo** is refused for the one before it, because it would lose that work. An undo puts the
stock back, and its value leaves the real cost, as does the plan it counted.

The **Cost** block puts what is **Planned** apart from what is **Real**: **Paid so far** is
the real cost of every time done, **Of which stock used** its part from the stock, and **Of
which planned, with nothing typed** its part from the plan. A task of a project has no such
block: its money is in the budget lines of the project, and its times done count no plan.

View-only members see everything and none of the buttons.

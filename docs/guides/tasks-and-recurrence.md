# Tasks and repeating

A task is something to do in the home: check the smoke detector, repaint the living room. Only the
title is required. Add the room, the item, a date, a budget and a procedure when you have them.

## Add a task

Tap **+** in the navigation, then **A task**. From the page of a room or of an item, **Add a task**
already knows where the task belongs. The other fields are in the sections of the
[form](../screens/task-form.md). You can add photos and files (the label, the manual in PDF) right
away.

## Done, in one tap

**Done**, the round button with a tick, is on every row of the list and on the page of every task.
The task is marked done today. If it repeats, the next time appears at once.

A banner offers **Undo**: it brings the task back as it was and removes the next time created. Once
you have worked on that next time (postponed it, added a note or a photo, done it), **Undo** is no
longer possible for the previous one.

Fill in the real date, the cost and a note afterwards, from **Details** in the history of the task.
**Skip this time** moves on to the next time without doing this one, for a season when the task does
not apply. **Postpone** moves the date. The task shows *Postponed*, and a banner offers **Undo** to
put the date back.

## How a task repeats

| Mode | The next date is |
| --- | --- |
| Once (**Repeat this task** unticked) | None: the task is finished when done. |
| Fixed date (**Count from** the due date) | The next date of the series that starts at the first date, for example the 15th of every month. |
| After the last time (**Count from** the day it is done) | The day it was done plus the interval: a filter changed on 3 March, every 6 months, is due again on 3 September. |

Months do what you expect. A task set on the 31st falls on the last day of shorter months. A task
set on 29 February falls on 28 February in other years. With **Fixed date**, a task done very late
does not bring back every date it missed: the next time is the first date of the series after today,
and the one not done yet stays on top of the list as late.

**Show from this many days before** keeps a task out of sight
until close to its date; 0 shows it as soon as it exists.

## Limit a task to a season

A **season** limits the task to some months. Pick spring, summer, autumn or winter (they follow the
hemisphere set on the page of the [home](../screens/home.md)), or **Custom months**: April to
October for the lawn, October to April for the heating. A date outside the season moves to the first
day of the next one.

With **Fixed date**, that first day is one more date of the series, not a new start.

## By use

Some upkeep follows use, not the calendar: the filter of a heat pump every 500 hours, the descaling
of a coffee machine every 200 cycles. In **Repeat**, tick **By use**. Give how far the counter goes
(**Comes back after**) and what it counts: hours, cycles, uses, litres or cubic metres. With
**Repeat this task** ticked as well, the task comes back at **the first of the two**: the calendar
date, or the use reaching its threshold.

Enter the counter on the page of the task (**When**, then **Save the reading**), or on the sheet of
a time done (the counter when it was done, the start of the next count). Home Assistant can send it
too. Each reading adds what the counter went up by since the last one. A counter that starts again
from zero counts from zero. The first reading only starts the count. Once the use reaches the
threshold, the task is due that day and shows on **To do**.

The phone application shows a task by use by its date and does not take readings yet: type them on
the web.

Dates are days with no time of day: a change of hour never moves a task.

## Write the procedure and the budget

The **How to do it** text accepts Markdown (titles, lists, bold, links). HTML and images are not
shown. The budgets (labour, materials) are planned amounts: enter the real cost when the task is
done. The [budget](budget.md) adds it all up.

## List what you need

In **What you need**, on the form and on the page of the task, list the stock items the task uses
and how many: three filters, two litres of paint. You can only choose items of the [stock](stock.md)
of the same home, each once. To remove a line, set its stock item back to the dash on the form, or
use **Remove** on the page.

**Done** takes the planned quantities from the stock, and the page of each stock item names the
task. **Undo** puts them back with new entries: nothing is erased from the stock history. Skipping
a task takes nothing.

If the stock holds less than needed, **Done** still goes through. The stock goes down to zero, never
below, and a message tells what was missing. Enter the quantity you really used afterwards, in the
**Details** of what was done (one field per stock item). Less puts the difference back. More takes
it as far as the stock allows.

## Name a contractor, a duration and a person

Choose one of the home's contractors, or **Add a contractor…** to add one on the spot. A task added
from an item starts with the provider of its maintenance contract. Each contractor has a
[sheet](../screens/contractor.md) that downloads as a contact file (.vcf) for your phone.

The estimated duration is a number and a unit (minutes to years), up to one year. The person the
task is assigned to is shown by their [display name](../screens/profile.md), never by their address.

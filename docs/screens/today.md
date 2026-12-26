# To do

What to do in a home, at `/h/<home id>/today/`. It is the screen to open every
day, and the one the application opens on: the [start page](start-page.md) leads to
it, with several homes on the [current home](my-home.md#the-current-home) or on all your
homes together. **To do** is
also linked from the [task list](tasks.md).

When a task due within 7 days lists a [stock item](stock.md) that is not in stock enough, a line
above the tasks says it (*2 stock items to buy before “Change the filter”*) and **To buy** opens
the [stock](stock.md) on that section.

The page is made of sections, in this order:

- **Overdue**: the arrears, oldest first, whatever the layout you chose. They are
  shown in red.
- What falls between today and your horizon, laid out by the **Group by** you chose
  in the [display preferences](display-preferences.md): by **urgency** (today, then
  coming up), by **room**, by **person** (who is in charge, with *Nobody yet* last)
  or by **calendar** (one section per day).
- **In season**: the tasks of the current season that are due beyond the horizon or
  have no date.

Each row shows the task, its room and item, and its state; a task made from a
report that has a photo also carries a **Photo** label, and one a member took in charge says
*"<person> is on it"*. **Done**, on the right
of the row, closes it in one tap, for every task. The page does not reload nor
move: the row shows the task as done, and a banner at the bottom of the screen,
above the bar, offers **Undo**, which puts the row back as it was. The banner
stays until the next action or page, and a screen reader announces it. If the
action did not go through (connection lost, server error, session ended), the same
place says so, and **Done** is usable again. It says **Not saved** only when the server
refused before doing anything (a refusal such as the security check, or a session that
ended); after a server error, a lost connection or a delay with no answer, the server may
have done the work, so it says to reload the page to see whether it was saved.
A row opens the [task](task.md).

- The **tabs** above the list switch between the three views of the To do section:
  **To do**, **All** (the [task list](tasks.md)) and **Calendar** (the
  [calendar](calendar.md) of the home). The current tab is marked; all three stay
  visible on a phone. To do is the root of its section: it has no back link.
- **Report a problem**, under the title, opens the [form](report-form.md) for this
  home. Every member has it, a view-only one included: it is often the only thing
  they do here. When reports are open, a line next to it says how many, with **See
  the reports**; the line is shown to the members who may write, never to view-only
  members (see [Reports](reports.md)).
- When the instance sends [notifications to devices](../guides/notifications.md#on-this-device)
  and this browser is not one of yours yet, a banner under the title asks **Receive the
  reminders on this device?**. **Turn on** asks the browser for its permission and adds the
  device with a name of its own, in one tap; **Later** hides the banner for seven days; **Do
  not ask again** hides it in this browser. Nothing is asked until you tap. In Safari on an
  iPhone or an iPad the banner says to install the application first. It is not shown where
  the browser blocks notifications, on a demonstration instance, or where nothing can be
  received.
- A task hidden until a few days before its date does not appear until then.
- Each section shows at most 200 rows; the task list holds the rest.

View-only members see the same page and none of the **Done** buttons.

## Nothing to do yet

When To do has nothing to show, it says **Nothing to do for now.**, or, when open tasks have no
date, how many: "Nothing planned soon: 5 tasks have no date.", with **Plan them**, which opens
the list of the tasks. A home that has neither a room nor a task also offers **Set up the
home**, the second step of [Add a home](new-home.md), to those who may change it. Below, a card
**Guide** offers **Open the guide**: the [guide](guide.md) walks through the application on an
example home. The card goes as soon as To do shows a task.

To do is also where a person lands after the last step of [Add a home](new-home.md), and after
joining a home from an invitation ("Welcome to Main house. Here is what needs doing.").

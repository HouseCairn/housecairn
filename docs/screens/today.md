# To do

What to do in your home, today and in the coming days. It is the screen to open every
day, and the one the application opens on: the [start page](start-page.md) leads to
it, with several homes on the [current home](my-home.md#the-current-home) or on all your
homes together. **To do** is
also linked from the [task list](tasks.md).

A banner under the title says the state of the home in one sentence: *1 thing overdue* (or
*Everything is up to date*) and how many tasks fall within the next seven days, with a ring that
fills with the share of open tasks that are not late. When something is to buy, a line under it
counts it (*4 items to buy, one of them for “Change the filter”*); when a task due within 7 days
lists a [stock item](stock.md) that is not in stock enough, it names the first one. The line opens
the [stock](stock.md) on its **To buy** section. There is no **Add a task** button on the page:
the **+** of the bar adds a task, a problem, a piece of equipment, a project or something to
restock.

On a computer, a second column stands beside the tasks: the projects going on (three at most,
each with its room, how many of its tasks are done and a bar, and its planned amount) and the first six rooms of the [home](rooms.md), as tiles. A phone shows
the tasks only.

## Sections

The page is made of sections, in this order:

- **Overdue**: the arrears, oldest first, whatever the layout you chose. They are
  shown in red.
- What falls between today and your horizon, laid out by the **Group by** you chose
  in the [display preferences](display-preferences.md): by **urgency** (**This week**, up to a
  week from today, then **Later**), by **room**, by **person** (who is in charge, with *Nobody
  yet* last) or by **calendar** (one section per day). Until you choose, the horizon is two
  months, so that a task due in a month shows under **Later**.
- **In season**: the tasks of the current season that are due beyond the horizon or
  have no date. Any other task with no date is not on this page: find it in **All**, or
  give it a date. When nothing else is to do, the page says how many tasks have no date and
  offers **Plan them**.

## Mark a task done

Each row shows the task, its room and item, and its state; a repeated task also says how
often it comes back (*every 6 months*). A task made from a report that has a photo also carries a
**Photo** label, and one a member took in charge says *"<person> is on it"*. **Done**, a round
button with a tick on the right of the row, closes it in one tap, for every task; its ring is
darker when the task is due or late. The page does not reload nor
move: the row shows the task as done, and a banner at the bottom of the screen,
above the bar, offers **Undo**, which puts the row back as it was. The banner
stays until the next action or page, and a screen reader announces it. If the
action did not go through (connection lost, server error, session ended), the same
place says so, and **Done** is usable again. It says **Not saved** only when the server
refused before doing anything (a refusal such as the security check, or a session that
ended); after a server error, a lost connection or a delay with no answer, the server may
have done the work, so it says to reload the page to see whether it was saved.
A row opens the [task](task.md).

## Tabs and shortcuts

- The **tabs** after the lists switch between the three views of the To do section:
  **To do**, **All** (the [task list](tasks.md)) and **Calendar** (the
  [calendar](calendar.md) of the home). The current tab is marked; all three stay
  visible on a phone. To do is the root of its section: it has no back link.
- **Report a problem**, under the tabs, opens the [form](report-form.md) for this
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

View-only members see the same page and none of the **Done** buttons. The column and the bar
count what is overdue on **To do** and what is to buy on **Stock**, and nothing at zero.

## Nothing to do yet

When To do has nothing to show, it says **Nothing to do for now.**, or, when open tasks have no
date, how many: "Nothing planned soon: 5 tasks have no date.", with **Plan them**, which opens
the list of the tasks. A home that has neither a room nor a task also offers **Set up the
home**, the second step of [Add a home](new-home.md), to those who may change it. Below, a card
**Guide** offers **Open the guide**: the [guide](guide.md) walks through the application on an
example home. The card goes as soon as To do shows a task.

To do is also where a person lands after the last step of [Add a home](new-home.md), and after
joining a home from an invitation ("Welcome to Main house. Here is what needs doing.").

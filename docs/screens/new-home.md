# Add a home

A new home is set up in three steps, at `/h/start/`, opened by **Add a home** (on the welcome
page and under the list of homes) and right after the [first account](first-account.md) of a
new instance. Each step can be skipped, and opened again later: what it already made is kept,
never made twice. The steps are plain forms and work without JavaScript.

1. **What do you call your home?** The name of the home. **Currency and seasons**, folded,
   holds the currency of the home's budget (an ISO 4217 code such as EUR) and its hemisphere
   (**Northern** or **Southern**, for the seasons of the tasks). Both come from the region your
   browser asks for (`en-AU` gives AUD and the southern hemisphere); without a region, EUR and
   the northern hemisphere. **Continue** creates the home, with you as its owner.
2. **Which rooms does it have?** Rooms to tick in one go (kitchen, living room, bathroom,
   hallway, utility room, office, garage, cellar, attic, outdoor) and a number of
   **Bedrooms**. **Continue** adds the rooms the home does not have yet; it removes none. Two
   bedrooms or more are named **Bedroom 1**, **Bedroom 2** and so on.
3. **What do you have at home?** The common equipment of the
   [templates](task-templates.md): smoke alarms, a boiler, a fireplace, mechanical
   ventilation, a hot water tank, gutters and so on, each with its number of tasks. The rest
   of the library (a pool, a pellet stove, a well, a robot mower...) is in
   [Add from a template](task-templates.md), once the home exists. Each one
   ticked becomes an item in the room it belongs in (smoke alarms in the hallway, the boiler in
   the utility room), or in the first room of the home, with the usual upkeep tasks of its
   templates, in your language. Equipment the home already has shows **Added**.

The tasks get their first date: spread from two days to eight weeks from today, the most
frequent first, so that the plan starts with nothing overdue and not all on the same day. A
seasonal task starts in its season. A task that comes back less often than once a year (the
replacement of the smoke alarms, ten years after they were made) has no date: you give it one
when you know it. Without any room, the tasks are made without an item.

The last step opens [Today](today.md) of the home, with a sentence on the plan: "Your
plan is ready: 9 tasks. First, on Sat, Jan 2: Test the smoke alarms." You change
or delete these tasks like any other, and add more later with **Add from a template**. A home
that has neither a room nor a task offers **Set up the home** on Today, which opens the second
step again.

The old address `/h/new/` leads to the first step. Opened from the first step of the
[guide](guide-scenario.md), it is still the one-page form that makes the example home: already
filled in (**Example house**, EUR, northern hemisphere, in French **Maison d'exemple**), with
**What the home has** unticked, as always. **Create the home** then makes the example home, not
a real one, and comes back to the guide. A second example home is refused while the first
exists ("You already have an example home. Delete it to make another.").

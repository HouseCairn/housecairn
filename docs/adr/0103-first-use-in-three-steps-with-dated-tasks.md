# 0103. The first use of a home in three steps, with dated tasks

- Status: accepted
- Date: 2026-12-25
- Completes: [0049](0049-task-templates.md) (templates added when a home is created) and
  [0053](0053-target-navigation-and-return-rule.md) (where a screen leads)

## Context

A new home was one form: a name, a currency, a hemisphere and boxes of equipment. It then
opened the settings of the home, and the tasks of the equipment had no date, so Today said
"Nothing to do for now." while five tasks waited. The rooms were added one by one, elsewhere,
and the equipment boxes made no item. The first administrator of a new instance landed on the
administration of the instance, and a person who joined a home from an invitation on its
settings: three first screens about how the application is configured, none about what to do
in the house.

## Decision

**A new home is set up in three steps, then opens on Today.**

1. `homes:start` (`/h/start/`): the name. The currency and the hemisphere are deduced from the
   region of the first language of `Accept-Language` that has one (`babel` gives its currency;
   a short list of territories gives the southern hemisphere), EUR and north without one, and
   shown folded, to change. The page draws a random `home_id` (the identifier a phone already
   gives, ADR 0077): a second send of the same page finds the home it made and goes on to step
   2 instead of making another. An identifier of a home of someone else is ignored and a new
   one drawn: it opens nothing of theirs.
2. `homes:start-rooms`: the room kinds, ticked in one send, and a number of bedrooms. Only the
   kinds the home lacks are made, and bedrooms up to the number given; nothing is removed.
3. `homes:start-equipment`: the equipment of the template library. Each piece the home does not
   have yet (no item of its name, no task of its templates) becomes an item in the first room of
   the kinds its templates name, or in the first room of the home, and the tasks of its
   templates are linked to that item. Without a room, the tasks are made without an item.

**The tasks are dated.** The tasks made by one send are ordered from the most frequent to the
least, and take evenly spaced first dates from 2 to 56 days after today: nothing is overdue on
the first day, and the plan does not start as a wall of tasks. A seasonal task out of its season
moves to the first day of its season. A task that comes back less often than once a year has no
date: its first time depends on the age of the equipment (smoke alarms are replaced ten years
after they were made), which the person knows and the application does not.

**Each step is a plain form** (no HTMX, no script needed), may be skipped, and opened again from
its address; sent twice, it makes nothing twice. Steps 2 and 3 lock the row of the home while
they look for what exists, so that two sends at once wait for each other (SQLite already takes
the write lock at the start of the transaction). They are for the roles that write in the home;
view only gets 403, another home 404, the example home of the guide 404, an archived home the
refusal of ADR 0089.

**Where people land.**

- After step 3: Today of the home, with one sentence on the plan ("Your plan is ready: 9
  tasks. First, on Sat, Jan 2: Test the smoke alarms.").
- The first administrator (`/setup/`): step 1, as everyone; the administration stays in More.
- A person who joins from an invitation: Today of the home ("Welcome to … Here is what needs
  doing."), never its settings.
- `homes:create` (`/h/new/`) sends a visit to step 1; it stays the one-page form of the guide's
  example home, and still accepts the post of a client of before.

**Today, when empty**, counts the open tasks without a date and links to the list of tasks; a
home with neither a room nor a task offers **Set up the home**, which reopens step 2.

The API gains nothing: each step does what the existing endpoints do (create a home, its rooms,
its items, tasks from templates), as `parity.py` records.

## Consequences

- A first plan exists on the first day, in the right rooms, and Today shows its first tasks.
- The dating is a choice of the application, not of the person: the dates are first dates, which
  the person moves like any other; `docs/screens/new-home.md` says how they are chosen.
- An equipment is recognised as present by the name of its item in the language of the request:
  after a change of language, step 3 may offer it again. Its tasks, if their titles are unchanged,
  still stop a second copy only in the same language.
- The one-page form of `/h/new/` remains for the guide; it can go once the guide uses the steps.

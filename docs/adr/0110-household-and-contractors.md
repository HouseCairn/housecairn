# 0110. Household and contractors

- Status: accepted
- Date: 2026-12-26
- Completes: [0043](0043-notifications-through-apprise.md) (reminders) and
  [0045](0045-generic-lists-with-other-tabs-and-audit-of-content.md) (contractors)

## Context

Two people keep one home, and they step on each other: both see the late task, each thinks the
other will do it, or both do it. A task done by a contractor is booked weeks ahead (the chimney
sweep, the boiler service), and what the household knows of the contractor (call again, never
again, the last price) lives in a note that nobody reads at the right time. A task missed during
a hard period drops under the noise of the new ones.

Constraints from earlier decisions: a function attaches to an object that exists, with no screen
of its own and no entry in a menu; a block with nothing in it is not shown; a message that leaves
the instance carries no more than the title of the task, the home, the date and a link; the
sync protocol grows only for what a phone must show.

## Decision

**"I take care of it".** `Occurrence.taken_by` is the person who took the open time in charge.
The task page offers **I take care of it** (or **Let go** once someone has it) next to the other
buttons of the time, the row on **To do** carries a label *"<person> is on it"*, and the page
says who takes care of it. One person at a time: someone else who already has it makes the request
a refusal, and any member who may write can let go, so that a person away does not hold a task.
The next time starts free; closing a time keeps who had taken it. A task is still *assigned* to
someone on its form (`Task.assignee`, unchanged): the assignee is who it is for, taking it is who
does it this time. The reminders follow the person who took the task, else its assignee, else every
member who may write.

**Appointment.** `Occurrence.appointment_on` is the day a contractor comes. It is recorded from the
task page (**Appointment**, only for a task that names a contractor), cannot be in the past and is
taken back with an empty date. Once recorded it replaces the date in the pill of the row, unless the
time is late, which stays shown. A task done by a contractor with no appointment shows **Appointment**
*To book with <contractor>* from 42 days before its date, and sends one message
(`Kind.BOOKING`, once for the time, from that day at the time of the person's reminders, never once
the time is late, quiet hours respected); the message holds the title, the home, the date and the
link, as a reminder does, and not the contractor.

**Verdict on a contractor.** `Contractor.standing` is empty, **Call again** or **Avoid**, shown on the
sheet, in the list and next to the contractor on a task. With the existing note it is what the
household keeps privately: neither is in the contact file. The sheet also shows the **last price**: the
amount typed on the latest done time of a task of the contractor that has one. It is read, not
stored, and is not the real cost (no stock, no plan): it is what the contractor asked.

**Weekly recap.** Once per ISO week, from Monday at the time of the person's reminders (or the first
run after, quiet hours respected), a person receives one message listing the tasks that are theirs to
do (as for the reminders) and late by more than 14 days (`Kind.RECAP`, key = the week). It stops for a
task when it is done or skipped, and when nothing is late by more than 14 days nothing is sent. It is on
by default and a person turns it off (`Preference.overdue_recap`, in the form of the reminders and in
the API), since a message that cannot be turned off is a nag.

**Where it stops.** The sync protocol does not carry `taken_by`, `appointment_on` nor `standing`:
a phone shows none of them, and a push cannot write them. They are kept by the server, shown by the web
and the API, and held in the export (optional in the published schema, empty in an archive of before:
`homes.archive_versions.ADDED`). The API shows `taken_by`, `taken_by_name` and `appointment_on` on an
occurrence, takes `POST .../take/`, `.../release/` and `.../appointment/`, and `standing` on a
contractor. Nothing here calls out to a service that is not configured.

## Consequences

- A migration of `tasks` (0017: three columns, added only) and of `notifications` (0005: one column
  and the two new kinds of message).
- A phone does not see who is on a task: two people on two phones can still do it twice, until the
  protocol carries it. That is a separate, later decision, to take when the phone shows it.
- The weekly recap is a new message for people who already had channels: it is on by default and says
  so in the release notes.
- Taking is a courtesy, not a lock: nothing stops another member from marking the time done.

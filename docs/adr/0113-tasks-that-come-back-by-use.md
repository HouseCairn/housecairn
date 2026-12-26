# 0113. Tasks that come back by use

- Status: accepted
- Date: 2026-12-26
- Completes: [0031](0031-tasks-occurrences-and-recurrence.md) (recurrence) and
  [0007](0007-authentication-and-api-tokens.md) (the `events` scope)

## Context

Some upkeep follows use, not the calendar: the filter of a heat pump every 500 hours, the
descaling of a coffee machine every 200 cycles, the salt of a water softener. A date picked by
hand comes too early for a house that runs the device little, too late for one that runs it a
lot. Home Assistant knows the counters of many devices and can send them; a person can also read a
counter and type it. Every maintenance integration of Home Assistant offers this, so a household
that comes from there expects it.

Constraints from earlier decisions: a function attaches to an object that exists (here, the task),
with no screen of its own and no entry in a menu; a block with nothing in it is not shown; the tool
that knows pushes to HouseCairn, which holds no token of Home Assistant; the protocol of the phone
grows only for what a phone must show, in a minor version.

## Decision

**A task by use.** A task gets a threshold and its unit (`Task.usage_threshold`, `usage_unit`:
hours, cycles, uses, litres or cubic metres). It is not a new mode of repetition: with no rule of the
calendar it comes back without a date after each time it is done; with one, the calendar keeps its
own date and the use, reaching the threshold first, makes the time due earlier. **The first of the
two wins.** In the task form, *Repeat* holds **By use**, folded, with the threshold and the unit;
the sentence under the fields says it (*"Comes back after 500 hours."*, or *"Or after 500 hours,
whichever comes first."*).

**Readings.** A reading is the value a counter shows now (`UsageReading`). The counter only goes up,
or starts again from zero when the device resets it: a reading adds to the use of the open time
(`Occurrence.usage_used`) what the counter went up by since the last reading, or its whole value when
it is lower (a reset). The first reading only starts the count. When the use of an open time reaches
the threshold, the time is due on that day (a postponement is taken back). A reading comes from:

- the page of the task, in the block *When*, shown for a task by use only;
- the sheet of a time done (*Details of what was done*), as the counter when it was done: counted on
  that time, the next time starts from it. Refused once readings came in for the next time;
- `POST .../occurrences/<id>/complete/` with `reading`, the counter now;
- `POST /api/v1/homes/<id>/readings/` (`task`, `value`, optional `taken_at` and `key`), for Home
  Assistant: a token with the `events` scope is enough, as for an event, and reads nothing else.

**Sent twice.** A retry is safe: the same `key`, or the same value at the same `taken_at` as the last
reading, answers `200` with the reading already there and counts nothing; the same key with another
value is refused. The same value again, later, adds nothing either, since the counter did not move.

**Bounds, said, never cut.** A value is from 0 to 9 999 999 999.99 with two decimals; `NaN`,
infinities, an exponent beyond it and text are refused. A reading cannot be in the future (beyond 5
minutes of clock skew), more than 100 years ago, nor before the last reading of the task: an
application sends them in order. The use of one time cannot pass 999 999 999 999.99: the reading that
would is refused with *"mark it done"*. The work of a reading is bounded: it reads and writes the task,
its open time and one row, whatever the number of readings before. A task keeps its 1 000 latest
readings; the older ones are removed, and the use they counted stays.

**Undo.** Undoing a time done takes the next time back, and its use with it: the use and the readings
of the next time return to the time reopened. Readings do not block an undo.

**Where it stops.** The threshold, the unit, the last reading, the use and the readings are the
server's. The sync protocol does not carry them: a phone shows a task by use as it shows any task, by
its date. A task by use with no rule of the calendar reads on a phone as a task done once; when a
phone closes it, the server makes its next time in the repairs of the push, with the id of a successor
(ADR 0077, need 2), so it comes back on the phones too. A date the use sets is an ordinary write of
`due_on`, sent to the phones. The export holds the fields and the readings (`usage_readings`); an
archive of before restores with no threshold. The CSV of the tasks has the threshold and the last
reading; importing it gives the last reading back as the start of the next count.

## Consequences

- A migration of `tasks` (0018: five columns and the table of readings, added only).
- The phone does not show the use nor take a reading until it learns them (lot M-F8 of the mobile
  app: its database, its recurrence in parity, the reading at done). Until then a household on the
  phone types the counter on the web, or lets Home Assistant send it.
- An undo made on a phone of a task by use only, whose next time the server made, does not bring the
  use of that next time back; the web and the API do.
- A gauge that goes down (the salt of a softener, the level of a tank) is not a counter: it is not
  covered here. It would be a threshold *at or below*, a separate decision.

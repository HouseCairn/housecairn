# 0109. The sheet of the home: its details, its suggestions and its diagnostics

- Status: accepted
- Date: 2026-12-26
- Completes: [0105](0105-library-of-about-forty-pieces-of-equipment-and-obligations-by-country.md)
  (the diagnostics were templates, with a list of dates left for later) and
  [0106](0106-papers-are-attachments-with-a-target-and-a-type.md) (the papers of the home had no
  screen)

## Context

A home was a name, a currency and a hemisphere. Nothing said what it heats with, when it was
built, where the water is cut off; the plan that the first use proposes could not be completed
from what the home is. The diagnostics that a seller or a landlord needs were tasks that come
back, with no list of the ones already made and no date they run out. And a paper of the home
itself (a report, a deed) could be uploaded but not seen.

## Decision

**The sheet is the page of the home.** No new screen: `/h/<home id>/` shows, in this order, what
describes the home, the tasks it suggests, the diagnostics, the papers. A block with nothing in
it is not shown to a person who may only read; the buttons to fill it are those of the block
itself, or the row **Details of the home** under Settings. The **+** sheet keeps its five
entries (ADR 0104).

**Eleven optional columns on `Home`, one migration.** The type of home (house, flat), the year
built, the floor area, the heating, the hot water, the sewage, a swimming pool, and four texts
for an emergency: where the water, the gas and the power are cut off, and notes. Each is empty
or null until someone says; none is required, and the form folds what is rarely filled in. They
are written by `update_home`, so the web, the API and the sync API say the same (ADR 0003). The
energy performance (DPE) of the home is not a column: it is a diagnostic, and the sheet has one
source for it.

**Suggestions, not a questionnaire.** What the sheet says becomes tasks offered on the same
page: *You heat with pellets: 3 tasks.* One rule per answer that implies a piece of equipment of
the library (`homes.suggestions.RULES`): a house has gutters, a pellet stove needs its upkeep, a
septic tank its inspection. An answer that implies nothing sure (heating by electricity, a
garden) suggests nothing. **Add** makes the item in its room and its dated tasks with the
function of the first use (`onboarding.add_equipment`), and the suggestion leaves the list once
the home has the equipment. Nothing is asked and nothing is added without a press. The list is
for members and managers; the API gives it to everyone who may read the home
(`GET /api/v1/homes/<id>/suggestions/`) and adds with `POST`.

**Diagnostics are rows, and their end is computed.** A `Diagnostic` has a type (DPE, electrical
installation, gas installation, other), a date, a result (a class A to G for a DPE, or a few
words) and, for *other*, a name. When it runs out is not stored: it is the date plus the
validity of the matching template of the library (`diag-dpe`, `diag-electricity`, `diag-gas`,
ADR 0105), so a rule that is corrected is corrected for the task that renews the diagnostic and
for every date at once, with one exception: a DPE made before 1 July 2021 ends at the limit
set by article D126-19 of the French construction code (31 December 2022 for one made from
2013 to 2017, 31 December 2024 for one made from 2018 to 30 June 2021) when that comes before
its ten years. Only the newest diagnostic of a type says when it runs out; it is **valid**,
**runs out soon** (within 90 days of its end) or **expired**. The rules are those of France; a
diagnostic of another type has no end. A date in the future is refused.

**The reminder is a task.** Ticking **Remind me before it runs out** makes the library's own task
(the one that renews the diagnostic, repeating after the last time) due 60 days before the end,
today at the earliest. Nothing links the task to the diagnostic afterwards: it is an ordinary
task.

**The report is a paper of the home.** The sheet lists the papers that belong to neither a task
nor a piece of equipment (ADR 0106) under **Papers**, with **Add a paper**
(`/h/<home id>/papers/new/`, the form of the other papers), so a diagnostic report is kept the
way an invoice is. No new file mechanism, no link between a diagnostic and its file.

**Archive, restore, API.** The eleven columns are in the `home` object of the archive, optional
in the archives made before (an empty sheet), validated like any other value on restore; the
diagnostics are a section of `homes.json`. The API reads and writes the columns on the home, and
has `diagnostics` (list, create, change, delete; `expires_on` and `state` are read only) and
`suggestions`. Roles and isolation are those of the other resources: a view-only member reads, a
stranger gets a 404.

## Consequences

- **The phone does not know the diagnostics.** They are not a row of the sync protocol
  (`homes.Diagnostic` is in `NOT_SYNCED` of the guard) and a restore records no change for them.
  The eleven columns of the home flow through the generic field map as additive fields, which a
  phone that does not know them ignores (ADR 0077). Showing the sheet on the phone, and
  carrying the diagnostics, is a later change of the mobile app and of the protocol.
- **The library is not filtered by country**, as in ADR 0105: the diagnostics rules are those
  of France and the screen says so only in their documentation. When the home has a country,
  the sheet can hide them.
- A suggestion stays while the home has no item or task of that equipment, by name; a person who
  does not want it cannot dismiss it yet.
- Deleting the report of a diagnostic does not touch the diagnostic.

## Alternatives

- **A questionnaire in the first use** (type of home, heating, pool): rejected, it adds steps
  to a first use decided in three (ADR 0103). The sheet is filled in when the person wants.
- **A stored end date on the diagnostic**: two sources for one fact, and a wrong date after a
  rule is corrected. Rejected.
- **A new kind of paper `diagnostic` and a date on the attachment**: changes the `tasks` table
  and the sync protocol for a label. Rejected; the diagnostic is the row, its report an
  ordinary paper.
- **The DPE class and date on the home**: a second source beside the diagnostics. Rejected.

# 0111. Reception of the works, and projects to start from

- Status: accepted
- Date: 2026-12-26
- Completes: [0050](0050-projects-quotes-and-budget-lines.md) (projects) and
  [0106](0106-papers-are-attachments-with-a-target-and-a-type.md) (papers)

## Context

Two moments make a person open a logbook of the home: the works that end, and the home that
changes hands. After works, the law gives the client warranties that run from the day of
reception, and the one that matters most (ten years) is claimed against the insurer named on an
attestation that is in a drawer, or nowhere. A project ended with a quote accepted and a budget
paid, and nothing in HouseCairn remembered what was owed afterwards. And moving in, or preparing
a sale, are the two projects everyone makes, each starting from the same blank page.

Constraints from earlier decisions: a function attaches to an object that exists, with no screen
of its own when the sheet is enough (the rules of the navigation); a file is a paper
(ADR 0106), so that there is one mechanism of files, erasure and export; an empty block is not
shown to a person who may only read.

## Decision

**The reception is three columns of the project, and reminders.** `Project` gains
`received_on`, `warranty_insurer` and `attestation`, and the link of a task to its project gains
`warranty_years`, which marks the reminder of one warranty. Nothing else is stored: the end of a
warranty is the date of reception plus its term, worked out when read.

- **The attestation is a paper of the home** (`Attachment` of kind `warranty`, no task, no
  item), kept by `Project.attestation`, which is the only place that names it. It goes with the
  project when the project is deleted, and a new one replaces the old, which is erased. It is
  not a `ProjectFile`: those are the photos and the quotes of the project, and a second kind of
  file in the same app would double the checks, the limits and the way out ADR 0106 settled.
- **Three terms**: one year (completion), two years (removable equipment) and ten years
  (structure). They are the terms of French law, read on Service-Public.fr (F2958 and F2034) on
  26 December 2026, and each reminder says so in its notes. The home has no country, so the form
  ticks the three by default and says what they are; a person elsewhere unticks them. The code
  holds no other country's rules, and none is guessed.
- **A reminder is a task of the project**, due `LEAD_DAYS` (30) before the warranty ends, never
  earlier than today; a warranty already over gets none. Recording the reception again moves the
  reminders that are open and leaves a done one as it is; unticking a term removes its reminder
  (a done one stays, out of the project). One reminder per term and project, by constraint.
- **Where it shows.** On the page of the project, a **Reception of the works** block after the
  quotes, with **Record the reception of the works** for a person who may write, when a quote is
  accepted; a project with no accepted quote and no reception shows nothing to anyone, and a
  reader sees the block once there is something in it. One form (`/projects/<id>/reception/`)
  records and corrects it; taking it back asks first. There is no new entry in a menu.
- **Rights and isolation** are those of the project: members and managers write, a view-only
  member reads, a project or a paper of another home is a 404.
- **The way out.** The export holds the new columns (optional in the published schema, empty in
  an archive of before: `homes.archive_versions.ADDED`) and the attestation among the papers of
  the home. The API shows the three fields, read-only, and records or takes back the reception
  by `POST` and `DELETE` on `projects/<id>/reception/`. The sync protocol does not carry them:
  the phone does not show the reception, and a field it could write would move no reminder.

**Projects to start from** are two lists in code, not data of a home: **Moving in** and
**Preparing the sale**, each a title, a goal and four steps with a number of days after the day
the project is made. `?start=<name>` on the form of a new project fills the title and the goal,
lists the tasks it will make and keeps the choice in a hidden field; saving makes the project
and the dated tasks in one transaction. An unknown name is ignored. A start holds no rule of a
country and no future function (it does not mention a logbook to hand over or a diagnostic
that is law somewhere).

## Consequences

- No new screen to learn but one form; the sheet of the project grows by one block that is empty
  for most projects, and absent then.
- A migration of `projects` (0006), added columns only, with no data to fill.
- A person who changes the date of a project's reception moves the open reminders, so a date
  typed wrong is cheap to fix.
- The mobile app does not see the reception until the protocol carries it; that is a later,
  separate decision, and the web and the API keep the data meanwhile.
- A third start is a few lines of `projects/starts.py` and its catalog; none was added without
  a person asking for it.

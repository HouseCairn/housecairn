# 0104. A bar of To do, Home, "+", Stock and More, and a sheet of additions

- Status: accepted
- Date: 2026-12-26
- Amends: [0017](0017-visual-system-and-brand.md) (the five sections and More in four groups) and
  [0053](0053-target-navigation-and-return-rule.md) (five sections)

## Context

The bar was Today, Rooms, Projects, Budget and More. People read "Projects" and "Budget" as a
works application, not as the upkeep logbook of a home; the stock, which the household reaches
when it is in front of a shelf or in a shop, sat two taps away under Rooms; and every list had
its own "Add" button, so adding something meant knowing which section owns it. On a computer,
More was unfolded under the sections: about twenty links of the same weight, most of them
technical (tokens, feeds, labels, API documentation).

## Decision

**Five entries, the same on a phone and in the column of a computer:** To do · Home · "+" ·
Stock · More (French: À faire · Maison · + · Stock · Plus).

- **To do** is Today under its new name. Its tabs are unchanged (To do, All, Calendar): All and
  the calendar stay reachable from it, and every address is unchanged.
- **Home** opens the rooms of the home. Equipment, Projects and Budget are linked from there
  (rows under the rooms), and still have their own addresses and tabs; the entry stays marked
  on all of them. The layout of Home is the work of a later change.
- **Stock** is the stock of the home, one tap from the bar, at the same address. It is no longer
  a tab of Rooms.
- **More** is a page of seven entries (settings of the home, household and roles, problems,
  contractors, account, notifications, help) and **Advanced settings**, a page of its own that
  holds the rest: my homes, QR labels, display preferences, calendar feeds, API tokens,
  security and sign-in, the instance (administrators only), the guide, the API documentation,
  the iOS beta and About. Nothing was removed. On a computer More is an entry of the column like
  the others, no longer unfolded.

**The "+" opens a sheet of what can be added**, in the home of the page (else the current
home): a task, a problem to report, a piece of equipment, a project, something to restock. Each
entry is the link to the form that already exists. From the root of a section the entries carry
`next`, so the form comes back to it with "added · Open" (ADR 0053); from any other page, and
from the page of the sheet, they carry none and the new record opens. A role that does not write sees the one entry it may use, the problem to
report; a person with no open home has no "+".

- **No script needed.** The "+" is a link to `/h/<home id>/add/`, a page that lists the entries.
  With script, a `<dialog>` that holds the same list opens over the page (`static/js/add-sheet.js`);
  a click with a modifier key still opens the page.
- The entries are built once, in `core/add_menu.py`, and shown by the dialog and by the page.

**The bar marks one entry per page**: a page belongs to the entry whose root leads to it
(`core/context_processors.py`). Rooms, items, projects and budget pages mark Home; the stock marks
Stock; the contractors, the calendar feeds and the pages of a home's settings keep marking More.

## Consequences

- A person adds anything from anywhere in two taps, and does not need to know which section
  owns it.
- Projects and Budget lose their place in the bar and gain one in Home; the way to them is one
  tap longer, and a person who used them daily will notice. Their addresses and tabs are intact,
  so saved links keep working.
- "To buy" is not an entry of the bar: it is the heading of the first section of Stock, planned
  with the stock work. "Something to restock" opens the stock item form until then.
- The pages of Advanced settings lead back to it, and it leads back to More, so the trail
  stays one tap per level.
- The mobile application keeps its bar until its own change; the two bars differ in the
  meantime.

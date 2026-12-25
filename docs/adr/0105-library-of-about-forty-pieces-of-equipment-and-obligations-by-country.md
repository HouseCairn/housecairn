# 0105. A library of about forty pieces of equipment, and obligations by country

- Status: accepted
- Date: 2026-12-25
- Completes: [0049](0049-task-templates.md) (the library of task templates) and
  [0103](0103-first-use-in-three-steps-with-dated-tasks.md) (the tiles of the first use)

## Context

The library had 14 pieces of equipment and 22 templates: smoke alarms, a boiler, a few
appliances. A home has more: a pool, a pellet stove, a well, a heat-pump, a robot mower. A plan
that does not name them is not credible in the first minute, and a person who has them types
the tasks by hand, which is where people give up.

Three questions came with the growth:

1. **The first use stays short.** Its third step shows one tile per piece of equipment (ADR
   0103). Forty tiles would bring back the wall the redesign removed.
2. **Some tasks are laws.** The yearly service of a boiler, the sweeping of a flue, the
   clearing of brush near a forest are obligations of one country, with a fine. Some are only
   advice. A rule of France written as a rule for everyone is false; an obligation quoted from
   memory or from a blog is worse.
3. **The home has no country.** A home records a currency and a hemisphere, not where it is
   (`Home` is not migrated here). The library cannot hide the rules of other countries.

## Decision

**A tile is a choice of the library, not of the code.** A piece of equipment may carry
`start: true` in `task_templates.yaml`: only those have a tile in the first use and in the form
of a new home. The 14 pieces of equipment of before keep their tile; the others (23 more,
37 in all, 62 templates) are found in **Tasks › Add from a template**, grouped by equipment, with
the room and the first date to choose. The posted form of the first use still accepts any
identifier of the library, so nothing breaks for a script or for a screen that predates the
change. Everything stays data in the YAML file, and no migration is needed.

**An obligation says so, names its country, cites an official source and the day it was read.**
In the library:

- `region` (ISO 3166-1 code) and a `note` that says what the rule is *in that country* and ends
  with what to do elsewhere. A test refuses a rule of a country whose note does not.
- `obligation: true` for a legal obligation, as opposed to a recommendation of a ministry, a
  maker or an association (the analysis of the water of a well, the yearly check of a
  microstation, the interval of a pool safety check are *not* obligations, and say so in their
  note). An obligation requires a `region` and a source on an official host (`.gouv.fr`,
  `.gov`, `.gov.uk`, `.europa.eu`); both the schema and the code refuse it otherwise.
- `source.read_on`, the day a person read the source (every template of a region has one; the new
  templates all do). The task made from the template copies it in its notes: *Source read on
  25 December 2026.* The date answers *how old is this rule*, the question a person asks
  before relying on a text that changes.

Every figure of an obligation was read on its source, and the source is the page of the
administration or the text of the law, not a summary: Service-Public.fr for the diagnostics, the
sanitary rules on flues and solid-fuel stoves, the sewage inspection and the clearing of brush;
the ministry of ecology for the heat pumps; Légifrance for the Public Health Code and the order
on gas hoses. Where two sources disagree, the library cites the law and keeps the note on what
the law says (a gas hose is replaced before the date printed on it; the law gives no number of
years).

**What a rule of one country shows today.** The page *Add from a template* says *legal
obligation in FR* or *rule of FR* beside the interval, and the note of the task says the rule
in that country and *elsewhere, follow the rules of your country*. The tile of the first use is
chosen among equipment that is useful anywhere (the smoke alarm); the boiler and the fireplace
tiles keep a French rule in their notes, as before. **The library is not filtered by country**,
because the home has none. When the fiche of the home records one (a later lot), the page can
hide the rules of other countries; the data needed is already there (`region`).

**Diagnostics are templates, not a new object.** The validity of the energy performance
diagnostic, of the electrical installation and of the gas installation (France) is a template of
the piece of equipment *Property diagnostics*: a task that comes back when the diagnostic
expires, only needed when selling or letting. A list of diagnostics with their dates in the
home sheet is a later lot, which will read these templates.

**The API gives the same facts.** `GET /api/v1/task-templates/` adds `start` to the equipment,
and `obligation` and `source.read_on` to the templates; nothing is removed.

**The language of an already-added piece of equipment no longer matters.** `is_added`
compared the item and the task titles in the language of the request, so sending the third step
in English after a French send made the equipment again. It now looks for the name or the titles
in any language of the library.

## Consequences

- A change of the library stays a pull request (ADR 0049); adding a country is adding templates
  with their `region`, source and `read_on`, and nothing else.
- A source that changes is found by its date, not by luck: a contributor can list the templates
  whose `read_on` is older than a year and read them again.
- The page *Add from a template* now lists 37 groups. Grouping them by area (heating, garden,
  appliances) is a design matter for a later lot; this one does not add a screen.
- A task made from a regional template in another country says *elsewhere, follow the rules of
  your country*: the person is informed, not protected. This is the price of a home without a
  country.
- The templates are read and trusted at the start of the process, as before; the schema is
  published with the documentation (`docs/_static/schemas/task-templates.schema.json`).

# Message

The one way HouseCairn describes itself. The website, the README of every
repository, this documentation and the GitHub descriptions reuse these words, so
that a newcomer reads the same thing everywhere. Change the message here first,
then everywhere it is quoted, in the same round of pull requests.

Writing rule: the paragraph gives the recurring upkeep, the repairs and projects,
and the yearly cost the same weight, and keeps the stock in the background.

## Headline

Your home's upkeep, remembered for you.

## Paragraph

HouseCairn is the upkeep logbook for your home. It
remembers the recurring upkeep of each room and appliance, so that nothing rests
on memory: for each task it knows the room, the date and the supplies, and
anyone in the household marks it done in one tap. It keeps your repairs and
projects with their quotes and contractors. And it shows what your home costs
you in a year: the yearly budget, and what the upkeep costs. The stock, with
what to buy, stays in the background, next to the tasks that use it. It is free
software that you host yourself, works on its own, and connects to Home
Assistant if you use it.

## Examples

Real situations, each covered by what exists on the `main` branch:

- **The smoke detector**: test it every six months and change its battery when
  it is due, without having to remember the last time.
- **The ventilation filter**: clean it every three months, and get a warning
  when the spare filters in stock run low.
- **The boiler**: its yearly service, with the brand, the model and the end of
  the warranty kept on the boiler's page.
- **Repainting the living room**: a project with its quotes and its budget
  lines (paint and primer, the painter for the ceiling), planned, committed and
  paid, and the paint reference kept on the room for next time.
- **The gutters**: cleared every autumn only, as a seasonal task.

## Who it is for, and what it is not

HouseCairn is for the people who live in a house or a flat, owners or tenants,
alone or as a household, who want one shared list instead of notes,
spreadsheets and memory.

It is not:

- **business maintenance software** (a CMMS) for buildings, sites or fleets;
- **a home automation app**: it drives no device and reads no sensor by itself.
  It works alongside [Home Assistant](https://www.home-assistant.io/), which
  calls HouseCairn, never the other way round;
- **a home inventory** of everything you own, nor a grocery and household
  manager: [Homebox](https://homebox.software/) and
  [Grocy](https://grocy.info/) do that well. HouseCairn keeps only the items
  that need upkeep (the boiler, the smoke detectors) and the supplies they use.

## Words people search for

Chosen from how comparable projects and sites describe themselves (listed
below). No search volume is claimed: these are the words they use, placed
naturally in a title, a first paragraph or a description, never as a list of
keywords.

English:

- home maintenance app, home maintenance tracker, house maintenance tracker
- home maintenance planner, maintenance tracker, recurring tasks
- renovation planner, renovation budget, home improvement
- self-hosted, Home Assistant, household

French:

- entretien de la maison, suivi de l'entretien de la maison
- carnet d'entretien maison, carnet d'entretien du logement
- suivi des travaux, travaux de la maison, budget travaux
- entretien de la chaudière, auto-hébergé, Home Assistant

### Sources

How comparable projects and sites name what they do (read on 2026-11-15):

- [HomeLogger](https://github.com/FrancisLaboratories/homelogger): "An open
  source self-hosted home maintenance tracker".
- [Homi](https://github.com/Yuss9/homi): "A private, self-hosted home
  maintenance journal"; GitHub topics `home-maintenance`, `maintenance-tracker`,
  `household`, `self-hosted`.
- [HomeKeeper](https://gethomekeeper.app/): home maintenance, warranties,
  inspections and costs.
- [Home Keeper for Home Assistant](https://github.com/prestomation/ha-home-keeper)
  and [Maintenance Supporter](https://github.com/iluebbe/maintenance_supporter):
  "tracking home maintenance" inside Home Assistant.
- [Grocy](https://github.com/grocy/grocy): "self-hosted groceries & household
  management", with chores and batteries.
- [Homebox](https://homebox.software/): "home inventory management".
- [HomeBook](https://monhomebook.fr/): « Le carnet d'entretien numérique de
  votre logement ».
- [Houskare](https://www.houskare.com/): « le carnet d'entretien numérique de
  votre maison ».
- [Hom'easy](https://hom-easy.com/carnet-entretien-maison): « Carnet
  d'entretien de la maison ».
- [Housemindr](https://housemindr.app/fr): « Suivi de l'entretien de la
  maison ».
- [CLÉA](https://clea.qualitel.org/particuliers): « l'entretien et la
  rénovation de votre logement ».

## Where it is used

- The website, `HouseCairn/website`: the first section of the home page, the
  page titles and descriptions, the Open Graph images.
- The README of each repository: `housecairn`, `website`,
  `home-assistant-addons`, `home-assistant-housecairn`, `housecairn-mobile`.
- The home page of this documentation and its description.
- The description of each repository on GitHub.

<p align="center"><img src="design/brand/housecairn-logo.svg" alt="HouseCairn" width="360"></p>

# HouseCairn

**Your home's upkeep, remembered for you.**

HouseCairn remembers the recurring upkeep of each room and appliance, keeps your
repairs and projects with their quotes and contractors, and shows what your home
costs you in a year. Free software you host yourself: no telemetry, no outside
account.

**[Try the demo](https://demo.housecairn.app)** (public accounts, [below](#demo))
&nbsp;·&nbsp;
**[Install it yourself](https://docs.housecairn.app/getting-started/install/)** (one container)

<p align="center">
  <a href="docs/assets/readme-today-desktop.png"><img src="docs/assets/readme-today-desktop.png" width="720"
     alt="The To do screen on a computer: one thing overdue (test the smoke detector, 3 days late), three tasks this week, a line saying one item is to buy, the projects in progress and a tile per room, each task with a Done button. Demo data."></a>
  <br>
  <sub><b>To do</b>: what is late, what is due and what is coming, each with a Done button. Demo data.</sub>
</p>

[![CI](https://github.com/HouseCairn/housecairn/actions/workflows/ci.yml/badge.svg?event=merge_group)](https://github.com/HouseCairn/housecairn/actions/workflows/ci.yml?query=event%3Amerge_group)
[![Image](https://github.com/HouseCairn/housecairn/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/HouseCairn/housecairn/actions/workflows/image.yml?query=branch%3Amain)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/HouseCairn/housecairn/badge)](https://securityscorecards.dev/viewer/?uri=github.com/HouseCairn/housecairn)
[![License: AGPL-3.0-only](docs/assets/license-badge.svg)](LICENSE)
![status: beta](https://img.shields.io/badge/status-beta-orange.svg)
[![Release](https://img.shields.io/github/v/release/HouseCairn/housecairn)](https://github.com/HouseCairn/housecairn/releases)
[![Container image](https://img.shields.io/badge/image-ghcr.io-2496ED?logo=docker&logoColor=white)](https://github.com/HouseCairn/housecairn/pkgs/container/housecairn)
[![Docs](https://img.shields.io/badge/docs-docs.housecairn.app-41BDF5)](https://docs.housecairn.app/)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django 5.2](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
[![Home Assistant add-on](https://img.shields.io/badge/Home%20Assistant-add--on-41BDF5?logo=homeassistant&logoColor=white)](https://github.com/HouseCairn/home-assistant-addons)
[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/HouseCairn/home-assistant-housecairn)

> [!WARNING]
> HouseCairn is beta software. Expect bugs and breaking changes between versions.
> Back up your data before every upgrade.

## The problem

The dates are in your head. The warranty paper is somewhere. Nobody remembers
when the ventilation filter was last changed. The bathroom costs more than the
quotes said, and the spreadsheet meant to track it has not been opened since
March. HouseCairn is one place for all of it, shared by the household.

## What it does

<table>
  <tr>
    <td width="25%" valign="top">
      <a href="docs/assets/readme-home-phone.png"><img src="docs/assets/readme-home-phone.png" width="180"
         alt="The Home screen on a phone: a tile per room with its state (up to date, soon, 1 overdue) and its next task. Demo data."></a>
      <br>
      <sub><b>Home</b>: a tile per room, with its state and its next task.</sub>
    </td>
    <td width="25%" valign="top">
      <a href="docs/assets/readme-item-phone.png"><img src="docs/assets/readme-item-phone.png" width="180"
         alt="The sheet of a piece of equipment on a phone, the espresso machine of the kitchen: its task and its stock items. Demo data."></a>
      <br>
      <sub><b>Equipment</b>: its tasks, its stock items, its photos and its papers.</sub>
    </td>
    <td width="25%" valign="top">
      <a href="docs/assets/readme-projects-phone.png"><img src="docs/assets/readme-projects-phone.png" width="180"
         alt="The Projects screen on a phone: the yearly budget of 6,000 with 2,670 left, and two projects in progress, repaint the living room and redo the bathroom, with what is left of each. Demo data."></a>
      <br>
      <sub><b>Projects</b>: with the yearly budget next to them.</sub>
    </td>
    <td width="25%" valign="top">
      <a href="docs/assets/readme-to-buy-phone.png"><img src="docs/assets/readme-to-buy-phone.png" width="180"
         alt="The Stock screen on a phone, opened on To buy: dishwasher salt, with a Bought button. Demo data."></a>
      <br>
      <sub><b>To buy</b>: what is running out, with Bought.</sub>
    </td>
  </tr>
</table>

### Upkeep, with nothing to remember

- **Tasks that come back**: every few days, weeks, months or years, on a fixed
  date or counted from the last time it was done (a filter changed on 3 March,
  every 6 months, is due again on 3 September), or **by use**: every 200 cycles
  of the coffee machine, from the readings of its counter.
- **Seasons**: the lawn from April to October, the heating from October to April.
- **To do**: what is late, what is due and what is coming, on one screen.
  **Done in one tap**, with Undo, Skip this time and Postpone.
- **Reminders** on your phone, by email, Telegram or another messaging app, a
  weekly recap of what is late, and calendar feeds for the calendar you already
  use.
- **Equipment**: the boiler, the smoke detectors, the espresso machine, with
  brand, model, warranty end date, photos and papers; replace one by another and
  keep its history.
- **Common tasks to start from**: a library of 37 pieces of equipment (smoke
  alarms, boiler, ventilation, gutters, dishwasher, swimming pool and more),
  with the legal obligations of a country and their official source.

### Repairs and projects

- **Problems**: anyone in the household reports what is broken, and turns it
  into a task.
- **Projects**: repaint the living room, redo the bathroom. Each has its steps,
  which are ordinary tasks, and projects to start from. Compare projects side by
  side to decide what comes first.
- **Quotes**: collect them, keep the PDF or the photo, accept one on the budget
  line it pays for.
- **Contractors**: a sheet per contractor, with their trade, their last price
  and a verdict (call again, avoid); download the contact, and record the day
  they come.
- **Reception of the works**: record the day, the insurer and the attestation,
  and get a reminder before each warranty ends (one, two and ten years; the
  rules of France).

### The budget of the year

- **A yearly budget** for the projects and the upkeep together: planned,
  committed, paid and left.
- **What the upkeep costs**: each task has its planned cost, its real cost once
  it is done, and what it comes to in a year, in the currency of your home.
- **Costs on one page**: by room, by project and by nature, from what you
  already entered. Nothing to type twice.

### And also

- **Stock and To buy**: what a task needs (three filters, two litres of paint)
  leaves the stock when you tap **Done**. Stock opens on what is running out;
  tick **Bought**, add something by its name, or share the list as text.
- **Room by room**: open the kitchen for its tasks, its equipment, what to buy
  for it, and its paint and coverings (colour, brand, reference, floor and
  wall). The home has its own sheet: its details, its diagnostics with the day
  they run out, and tasks suggested for it.
- **A household**: invite the others, as manager, member or view only, and put
  someone on a task.
- **A logbook in one PDF**: for a sale, an insurer, a tenant, a year in review,
  an emergency or a claim. It holds only what you can already read, and leaves
  out names, contacts and prices unless you tick the box.
- **Papers kept with the equipment**: a warranty, an invoice, a proof. With
  Paperless-ngx, documents are pushed to the right sheet by a workflow, and stay
  in Paperless-ngx.
- **QR labels**: stick a printed label on the boiler; scanning it opens its page.
- **Your data, out and in**: CSV import and export, and a full export of a home.
- **Phone app**: in beta on iPhone, offline first
  ([housecairn-mobile](https://github.com/HouseCairn/housecairn-mobile)).
- **Home Assistant**: optional (see [Integrations](#integrations)).

## How it compares

| | HouseCairn | A spreadsheet | A reminder or calendar app | Professional maintenance software (CMMS) |
| --- | --- | --- | --- | --- |
| Repeats a task counted from the last time it was done, or by use | Yes | Manual | Partly | Yes |
| Ties a task to a room and to a piece of equipment | Yes | Manual | No | Yes |
| What a task needs, stock lowered on Done, a To buy list | Yes | Manual | No | Yes |
| Planned cost per task, and a budget for renovation projects | Yes | Manual | No | Partly |
| Shared by a household, with roles | Yes | Partly | Partly | Yes |
| A logbook to hand over, in one PDF | Yes | Manual | No | Partly |
| Runs on your own server, with no tracking | Yes | Depends on the tool | Depends on the tool | Depends on the tool |
| Made for a home, and simple to use | Yes (beta) | Partly | Yes | No |

This describes each kind of tool in general: products differ. HouseCairn is
beta software and has not been used in a real home for long.

## One example: descaling the espresso machine

<img src="docs/assets/readme-example-descaling.png" width="300" align="right"
     alt="The Descaling task of the demo home on a phone: in the kitchen, on the espresso machine, due today, three months after the last time, with Done, Postpone and Skip this time, and under What you need, one water filter, 2 units in stock at 7.90 each.">

1. A task, *Descaling*, every three months.
2. It belongs to the *Espresso machine* of the kitchen.
3. It needs one water filter at 7.90, taken from the stock each time you tap **Done**.
4. The budget plans it at 31.60 a year.
5. The stock goes down, and the filter is marked **To buy** before you run out.

The [Examples](https://docs.housecairn.app/guides/examples/) page follows this job and a
bathroom renovation, with its quotes and its budget, step by step.

<br clear="right">

More jobs of the same kind:

- test the smoke detector every six months, without remembering the last time;
- book the yearly boiler service, with the boiler's model and warranty at hand;
- repaint the living room, with its quotes and its budget, planned, committed
  and paid.

<p align="center">
  <a href="https://housecairn.app/video/"><img src="docs/assets/readme-tour-video.png" width="480"
     alt="Watch the two-minute tour of HouseCairn: the Today screen on a phone, with overdue, today and coming-up tasks."></a>
  <br>
  <a href="https://housecairn.app/video/"><b>Watch the two-minute tour</b></a>
  (English, French subtitles: <a href="https://housecairn.app/fr/video/">version française</a>).
  <br>
  <sub>Filmed before the new look of the application; the screenshots above are the current screens.</sub>
</p>

## Who it is for

The people who live in a house or a flat, owners or tenants, alone or as a
household. HouseCairn works on its own. It is not business maintenance software
(CMMS), nor a home automation app: it works alongside Home Assistant if you use
it.

Website: <https://housecairn.app>. Documentation, in English and French:
<https://docs.housecairn.app>.

## Demo

Try it in a browser at <https://demo.housecairn.app>, with one of these public
accounts:

| Account | Address | Password |
| --- | --- | --- |
| Administrator | `admin@example.com` | `housecairn-demo` |
| User | `user@example.com` | `housecairn-demo` |

What you enter there is public, and everything is erased and loaded again every
night at 03:00 (Europe/Paris). The demo sends nothing (no email, no
notification) and its settings are read only.

## Quick start

Try it on your computer, from the source, with [uv](https://docs.astral.sh/uv/)
and GNU gettext installed:

```sh
git clone https://github.com/HouseCairn/housecairn.git && cd housecairn
cp .env.example .env    # development settings (DEBUG=true)
mkdir -p data           # the SQLite database and the uploaded files
uv sync --locked
uv run python manage.py compilemessages --ignore=.venv --ignore=docs
uv run python manage.py migrate
uv run python manage.py setup_code   # prints a one-time first-account code
uv run python manage.py runserver
```

Open <http://localhost:8000/setup/>, give the code, your name, your email
address and a password: you are the administrator of the instance. Then create
your home.

To run it on a server, HouseCairn is a single container,
`ghcr.io/housecairn/housecairn`, for `linux/amd64` and `linux/arm64`, with
SQLite by default and PostgreSQL as an option, behind a reverse proxy that
terminates HTTPS. Follow [Install with Docker Compose](https://docs.housecairn.app/getting-started/install/),
then [First start](https://docs.housecairn.app/getting-started/first-start/).

## Integrations

HouseCairn works fully on its own; every integration is optional and off by
default.

- **Home Assistant**, in two repositories of its own:
  - [home-assistant-addons](https://github.com/HouseCairn/home-assistant-addons):
    HouseCairn as a Home Assistant app (add-on), opened in Home Assistant's
    sidebar through ingress.
  - [home-assistant-housecairn](https://github.com/HouseCairn/home-assistant-housecairn):
    an integration, installed with HACS, that shows the tasks of a home as
    sensors and a to-do list, and marks a task done from Home Assistant. It
    uses a HouseCairn API token; HouseCairn never holds a Home Assistant token.
- **Sign-in** with a password, a passkey or single sign-on (OpenID Connect).
- **Notifications** through [Apprise](https://github.com/caronc/apprise) URLs,
  and **calendar feeds** (iCalendar) for any calendar application.
- **REST API** (`/api/v1/`), with tokens limited to chosen homes and rights:
  see [API](https://docs.housecairn.app/api/).
- **Paperless-ngx** (documents): a Paperless-ngx workflow pushes a document to
  the sheet of a piece of equipment or of the home, where it is kept as a paper.
  HouseCairn keeps its number and its link, never the file, and holds no
  Paperless-ngx token. **Sure** (actual spending): planned.

## The HouseCairn repositories

- [housecairn](https://github.com/HouseCairn/housecairn): the web application
  (this repository).
- [home-assistant-addons](https://github.com/HouseCairn/home-assistant-addons):
  HouseCairn as a Home Assistant app (add-on).
- [home-assistant-housecairn](https://github.com/HouseCairn/home-assistant-housecairn):
  the Home Assistant integration (HACS).
- [housecairn-mobile](https://github.com/HouseCairn/housecairn-mobile): the
  phone app for iOS and Android. The iPhone beta is open on
  [TestFlight](https://testflight.apple.com/join/eygTuxTT) (iPhone, TestFlight
  required); the app is not on the App Store or Google Play yet.
- [housecairn-relay](https://github.com/HouseCairn/housecairn-relay): the relay
  for the end-to-end encrypted household sync of the phone app, in development.
- [website](https://github.com/HouseCairn/website): the site
  <https://housecairn.app>.

## Project status

**Beta: [v1.0.0-beta.2](https://github.com/HouseCairn/housecairn/releases/tag/v1.0.0-beta.2);
latest release: [v0.7.0](https://github.com/HouseCairn/housecairn/releases/tag/v0.7.0).**
It has not been used in a real home for any length of time yet, and what it
stores can still change shape between versions: try it, and keep a backup
of what you enter. Released images are tagged `X.Y.Z`, `X.Y` and `latest`;
beta pre-releases `X.Y.Z-beta.N` and `beta`, which never move `latest`;
`edge` and `sha-<commit>` follow the `main` branch and are for testing only.

## Privacy and security

- **Self-hosted**: your data stays on your server, in one volume (or your
  PostgreSQL database).
- **No telemetry, no tracker, no external resource**: the pages load nothing
  from another site, and HouseCairn makes no outgoing connection you have not
  configured (email, notifications, single sign-on).
- **Secure defaults**: HTTPS required in production, strict content security
  policy, rate-limited sign-in, an instance administrator who cannot read the
  homes' content. Every published image carries a signed build provenance and
  an SBOM: see [Verify an image](https://docs.housecairn.app/security/verify-image/).
- To report a vulnerability, see [SECURITY.md](SECURITY.md); do not open a
  public issue.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions require signing the
[Contributor License Agreement](CLA.md) and a `Signed-off-by` line on each
commit. Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). AI coding
agents start with [AGENTS.md](AGENTS.md).

HouseCairn is developed with an AI coding agent, under human review. Each pull
request is reviewed by a second AI model, then read and merged by the human
maintainer, who is responsible for what enters the repository. Every pull
request states which AI tool and model were used.

## License

HouseCairn, by Robvred. Copyright (C) 2026 Robvred.

HouseCairn is licensed under the
[GNU Affero General Public License v3.0 only](LICENSE)
(`AGPL-3.0-only`), with the additional terms in [NOTICE](NOTICE): modified
versions must keep the author attribution given there, and the HouseCairn name
and logo are not licensed as a trademark.

Self-hosting HouseCairn is free, for everyone, under this license. An official
paid hosted offering may exist in the future; it would not change the license
of the code.

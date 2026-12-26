<p align="center"><img src="design/brand/housecairn-logo.svg" alt="HouseCairn" width="360"></p>

# HouseCairn

**Your home's upkeep, remembered for you.**

HouseCairn is the upkeep logbook for your home: tasks by room and appliance,
reminders, and what to buy. Projects and budget come second.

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

<p align="center">
  <a href="https://housecairn.app/video/"><img src="docs/assets/readme-tour-video.png" width="720"
     alt="Watch the two-minute tour of HouseCairn: the Today screen on a phone, with overdue, today and coming-up tasks."></a>
  <br>
  <a href="https://housecairn.app/video/"><b>▶ Watch the two-minute tour</b></a>
  (English, French subtitles: <a href="https://housecairn.app/fr/video/">version française</a>)
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/assets/readme-today-desktop.png"><img src="docs/assets/readme-today-desktop.png" width="600"
         alt="The Today screen on a computer: two overdue tasks (change the smoke detector battery, 3 days late; clean the cooker hood filter, 1 day late), two tasks due today and the boiler service coming up, each with its room, its item and a Done button."></a>
      <br>
      <sub><b>Today</b>: what is late, what is due and what is coming, each with a Done button.</sub>
    </td>
    <td width="50%" valign="top">
      <a href="docs/assets/readme-item-phone.png"><img src="docs/assets/readme-item-phone.png" width="190"
         alt="An item on a phone: the gas boiler of the utility room, with its brand and model, installation date, warranty end date, a Photos section and the boiler service task."></a>
      <br>
      <sub><b>Every item has its page</b>: brand, model, warranty end date, photos and its tasks.</sub>
    </td>
  </tr>
</table>

## The problem

The dates are in your head. The warranty paper is somewhere. Nobody remembers
when the ventilation filter was last changed, or which size it takes. The
renovation costs more than the quotes said, and the spreadsheet meant to track
it has not been opened since March. HouseCairn is one place for all of it, and
everyone in the household can use it.

## What it does

### Never forget the upkeep

- **Tasks that come back**: every few days, weeks, months or years, on a fixed
  date or counted from the last time it was done (a filter changed on 3 March,
  every 6 months, is due again on 3 September).
- **Seasons**: the lawn from April to October, the heating from October to April.
- **Today**: what is late, what is due and what is coming, on one screen.
- **Done in one tap**, with Undo, Skip this time and Postpone.
- **Reminders** on your phone, by email, Telegram or another messaging app, and
  calendar feeds for the calendar you already use.

### Know what it costs

- **Supplies on the task**: three filters, two litres of paint. Tap **Done** and
  the stock goes down; a **To buy** mark appears before you run out.
- **Equipment**: the boiler, the smoke detectors, the espresso machine, with
  brand, model, warranty end date and photos.
- **The cost of each task**: planned in advance, real once it is done, in the
  currency of your home.
- **A budget for the year, by room**, and what is left of it.

### Plan your renovation work

- **Projects**: repaint the living room, redo the bathroom. Each has its steps,
  which are ordinary tasks.
- **Quotes and contractors**: collect quotes, keep contacts, accept one.
- **Budget**: what you planned, what you committed to, what you paid, and
  whether you are over.

### All of it, room by room

Everything is filed under the rooms of your home. Open the kitchen: its tasks,
its equipment, what to buy for it, and its paint and coverings (colour, brand,
reference, floor and wall).

### And also

- **A household**: invite the others, as manager, member or view only.
- **Problems**: anyone can report what is broken, and turn it into a task.
- **QR labels**: stick a printed label on the boiler; scanning it opens its page.
- **Your data, out and in**: CSV import and export, and a full export of a home.
- **Phone app**: in development, with an iOS beta open (see the repositories below).
- **Home Assistant**: optional and experimental (see Integrations).

## How it compares

| | HouseCairn | A spreadsheet | A reminder or calendar app | Professional maintenance software (CMMS) |
| --- | --- | --- | --- | --- |
| Repeats a task counted from the last time it was done | Yes | Manual | Partly | Yes |
| Ties a task to a room and to an item | Yes | Manual | No | Yes |
| Supplies attached to tasks, stock lowered on Done | Yes | Manual | No | Yes |
| Planned cost per task, and a budget for renovation projects | Yes | Manual | No | Partly |
| Shared by a household, with roles | Yes | Partly | Partly | Yes |
| Runs on your own server, with no tracking | Yes | Depends on the tool | Depends on the tool | Depends on the tool |
| Made for a home, and simple to use | Yes (beta) | Partly | Yes | No |

This describes each kind of tool in general: products differ. HouseCairn is
beta software and has not been used in a real home for long.

## One example: descaling the espresso machine

<img src="docs/assets/readme-example-descaling.png" width="300" align="right"
     alt="The Descaling task of the demo home after it was done once: due again in three months, in the kitchen, on the espresso machine, 7.90 each time from the stock, 31.60 a year, and one water filter left in stock.">

1. A task, *Descaling*, every three months.
2. It belongs to the *Espresso machine* of the kitchen.
3. It uses one water filter at 7.90, taken from the stock each time you tap **Done**.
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

It is for the people who live in a house or a flat, owners or tenants, alone or
as a household. It is free software that you host yourself, and it works on its
own. It is not business maintenance software (CMMS), nor a home automation app:
it works alongside Home Assistant if you use it.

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

- **Home Assistant**, experimental, in two repositories of its own:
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
- **Paperless-ngx** (documents): partial, a quote keeps the number and the link
  of its document; nothing is read from Paperless-ngx yet. **Sure** (actual
  spending): planned.

## The HouseCairn repositories

- [housecairn](https://github.com/HouseCairn/housecairn): the web application
  (this repository).
- [home-assistant-addons](https://github.com/HouseCairn/home-assistant-addons):
  HouseCairn as a Home Assistant app (add-on).
- [home-assistant-housecairn](https://github.com/HouseCairn/home-assistant-housecairn):
  the Home Assistant integration (HACS).
- [housecairn-mobile](https://github.com/HouseCairn/housecairn-mobile): the
  phone app for iOS and Android, in development, not on the stores yet.
  [Join the iOS beta via TestFlight](https://testflight.apple.com/join/eygTuxTT) (iPhone, TestFlight required).
- [website](https://github.com/HouseCairn/website): the site
  <https://housecairn.app>.

## Project status

**Beta: [v1.0.0-beta.1](https://github.com/HouseCairn/housecairn/releases/tag/v1.0.0-beta.1);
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

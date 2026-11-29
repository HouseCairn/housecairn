# Data

The kinds of data HouseCairn keeps, how sensitive each is, where it lives, who
reaches it, how long it stays and how it is erased or taken out. The operations
themselves are described in [Export and deletion](../administration/data.md) and
[Data and backups](../administration/backup.md).

## Classification

| Class | Data | Protection |
| --- | --- | --- |
| Secret | `SECRET_KEY`; the SMTP password, the client secrets of sign-in providers, the addresses of notification channels, the Web Push private key and the endpoints of browsers; passwords, TOTP secrets, recovery codes; API and mobile app tokens, calendar feed addresses, invitation links. | Never shown again once entered, never in an export, the audit log or the logs. Kept encrypted (instance secrets), hashed (passwords, tokens, feeds, invitations), or by django-allauth (second factors). See [Cryptography](cryptography.md). |
| Personal | Email address and display name of each person, language and display preferences, sessions (address and browser), known browsers, the account entries of the audit log. | Visible to the person, and to the members of a home for the name; the instance administrator sees accounts but no content of the homes ([ADR 0022](../adr/0022-instance-administrator-without-content.md)). |
| Data of a home | Rooms, items, tasks and their history, stock, projects, quotes, budget, events received, reports, photos and attached files, the audit log of the home. | Reached only through the homes of a member, by role ([ADR 0006](../adr/0006-home-scoping.md), [ADR 0020](../adr/0020-household-roles-and-invitations.md)); photos stripped of their metadata at upload. |
| Logs | Process logs (requests, errors, the worker); the audit log of the instance. | Standard output of the container, kept by the container runtime; the secret of every address that carries one (calendar feed, invitation, email confirmation, password reset, sign-in callback) masked in every handler, tracebacks included (`src/housecairn/core/log_redaction.py`, [Logging](logging.md)). Releases before this masking wrote invitation and password reset links in clear in the access log and in the warning of a 4xx answer. The masking recognises the addresses as listed in [Logging](logging.md), with the limits stated there. |

## Where it lives

| Place | Holds |
| --- | --- |
| Database (SQLite in `/data/db.sqlite3`, or PostgreSQL) | Everything above except the files, the key and the process logs. |
| `/data/media/` | Photos, attached files, labels, quote files, reports, export archives made in the background. |
| `/data/secret_key` or the `SECRET_KEY` variable | The key; leave it out of the volume by setting the variable ([ADR 0060](../adr/0060-secret-key-apart-from-the-backups.md)). |
| Environment variables | Settings fixed by the administrator, possibly the SMTP password and the client secret of a provider. |
| Standard output | Process logs. |
| Browser | The session cookie, and the pages the service worker keeps for reading offline, forgotten at sign-out ([ADR 0065](../adr/0065-installable-application-and-offline-reading.md)). |
| Mobile app | A copy of the homes it syncs and its tokens ([ADR 0077](../adr/0077-sync-api-for-the-mobile-app.md)). |

## Who reaches it

| Who | Reaches |
| --- | --- |
| The person | Their account, their sessions, tokens, feeds and devices, the account entries of the audit log. |
| Members of a home | Its data, by role: read only, member, owner. Only owners export, restore and delete. |
| Instance administrator | Instance settings and accounts; no data of a home they do not belong to, no password or address to change in the Django admin. |
| Third-party tools | What their token's scopes and homes allow. |
| Operator of the server | Everything: the database, the volume, the logs and the key. |

## Retention and erasure

| Data | Kept | Erased |
| --- | --- | --- |
| Account | Until the person deletes it. | **Delete my account** erases the account, its sign-in methods, devices, tokens, feeds, invitations and the homes where it is the only member; the audit log of the account goes with it, and the logs of homes and of the instance keep their entries without saying who. |
| Home | Until an owner deletes it. | Deleting a home erases its data, its audit log and its files at once, for all its members, with no grace period. |
| Sessions | Until sign-out, the idle limit (7 days by default) or the absolute limit (30 days by default) ([ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md)). | Ended from the list of sessions; changing the password ends the other sessions. |
| API tokens | Until they expire (90 days by default) or are revoked. | Revoked from the account. |
| Export archives made in the background | At most 24 hours and 3 downloads. | Removed by the worker within the hour after. |
| Audit logs | As long as their home, the instance, or the account. | With the home or the account; there is no automatic expiry. |
| Process logs | As the container runtime keeps them. | By the operator. |
| Backups | As the operator keeps them. | When they expire: deleted data stays in them until then. |

## Export

An owner exports all the data of a home as a zip with a JSON Schema
([Export of a home](../administration/data.md#export-of-a-home),
[ADR 0048](../adr/0048-export-format-and-restore.md)). The archive never holds a
secret: no token or its digest, no feed address, no invitation link, no
notification address, no password, no setting of the instance. The export is
written to the audit log of the home.

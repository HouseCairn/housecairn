# Logs

HouseCairn keeps two families of logs. The **process log** is what the container writes on its standard output and standard error: start-up, requests, warnings, errors. The **audit log** is a table of the database that says who did what to a home, to the instance or to an account, and is read on screens. This page lists both, so that an operator knows what is written, where, in which format, what is kept out, and for how long. The kinds of data and their retention are in [Data](data.md).

## Process log

The container runs two processes under the entry point: the web server (gunicorn) and the task worker (django-q2, `manage.py qcluster`). HouseCairn writes no log file: everything goes to the standard streams, and the container runtime collects it.

| Source | Written to | Level | Format |
| --- | --- | --- | --- |
| Application and Django (every `housecairn.*` logger, `django.*`, and the task worker) | Standard error, through the one handler of the root logger (`LOGGING` in `src/housecairn/settings.py`) | `LOG_LEVEL`, `INFO` by default; `django.*` stays at `INFO` | The message alone: no time, no level, no logger name, no process number. |
| gunicorn error log (`--error-logfile=-`) | Standard error | gunicorn's own `info`, not changed by `LOG_LEVEL` | `[2026-01-31 08:00:00 +0000] [7] [INFO] message` (time, process number, level, message). |
| gunicorn access log (`--access-logfile=-`) | Standard output | The same `info` | gunicorn's default access format: client address, time, request line, status, size, referer, browser. |
| Entry point (`src/housecairn/entrypoint.py`) | Standard error | Not leveled | `housecairn: message`, with no time. Start-up steps, a generated secret key file, a child process that exited, the stop, a failed health check. |

Things to know when reading or shipping these logs:

- **`LOG_LEVEL`** is read by the root logger only (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). It sets the level of the `housecairn.*` loggers and of the task worker (the django-q2 logger has no handler of its own here and follows the root logger). It does **not** set the level of Django: `LOGGING` puts the `django` logger at `INFO`, the level of Django's own configuration, so the `django.*` loggers stay at `INFO` whatever `LOG_LEVEL` is. `LOG_LEVEL=ERROR` therefore hides an `INFO` line of the application but not a `django.request` warning. It does not change the two gunicorn logs. See [Variables](../administration/variables.md).
- **The lines of the application carry no time and no level.** The container runtime adds the time of arrival when it is told to (`docker logs --timestamps`), and a log collector adds its own. Do not rely on the text of a line to date it.
- **Loggers the code writes to**: `housecairn.security` (the creation of the first administrator; at `INFO`, a sign-in through a provider refused because no account matches and sign-up is closed; at `INFO`, a display name from a provider that was ignored, with the reason and the names of the claims, never their values), `housecairn.mail` (a mail not delivered, with the class of the error only), `housecairn.notifications` (a notification or a push not sent, with the class of the error or the status), `housecairn.settings` (a stored setting or a provider secret that cannot be read), `housecairn.accounts` (an invalid session limit), `housecairn.files` (a file or an archive that could not be removed), `housecairn.barcodes`, `housecairn.projects` (a lookup or a link preview that failed), `housecairn.demo`, and the modules of the stock, task and project services under their own names. Django adds its own, among them `django.request`, which warns of an answer with a 4xx or 5xx code and names the path.
- **Django's own handlers are removed.** Django's default configuration gives the `django` logger a console handler that writes a second copy of every line when `DEBUG=true`, and a handler that mails errors to `ADMINS`, both without the redaction filter. `LOGGING` gives `django` no handler of its own: it writes through the root handler only, whatever `DEBUG` says. The request lines of `manage.py runserver` (`django.server`, development only) have their own handler, with the filter.
- **A traceback is written by four calls** (`logger.exception`): a failed barcode lookup, a link preview, the archive of a background export, a test message of a notification channel. The text of the exception is the one the failing library produced; the filter masks the addresses listed below in it too, and nothing else.
- **The libraries `apprise` and `urllib3` are silenced** (`src/housecairn/notifications/outbound.py`): their loggers are set above `CRITICAL` and do not propagate, because a notification address is a secret and a plugin may print it.

### What is kept out of the process log

| What | How | Where to read it |
| --- | --- | --- |
| The secret of an address that carries one: a calendar feed `/calendar/feed/<secret>.ics`, a home invitation `/invitations/<secret>/`, an instance invitation `/join/<secret>/`, the email confirmation `/accounts/confirm-email/<key>/`, the password reset `/accounts/password/reset/key/<uidb36>-<key>/`, and the `code` and `state` of the query string of a sign-in provider's callback `/accounts/oidc/<provider>/login/callback/` | The fixed part of the path is kept and the secret replaced by `***` (`/join/***/`, `code=***`). The routes are listed once, in `SECRET_ROUTES`; a filter on **every** handler of the process (`RedactSecrets`) masks them in the message, the traceback and the stack of each record, from the application, Django, the task worker or a library; the gunicorn logger class (`housecairn.core.gunicorn_logging.Logger`) puts the same filter on its error log ("Error handling request <uri>") and masks every text field of the access line, the Referer and the query string alone (`%(q)s`) included. The path is matched in any case, with a slash or a letter of its fixed part written percent-encoded, with any segment after the secret, and, for a calendar feed, with or without the `.ics` suffix (the address without it answers 404 and is logged all the same). In the query string, the names of the parameters are percent-decoded before they are compared, and the value of a `next` parameter that is an address of the list once decoded as far as it goes (five times at most; a value still encoded after that is masked whole) is replaced by `***`. A test walks every route of the application, django-allauth and the administration site included, and fails on a path parameter that looks like a secret (by its name or a free-text converter) and is neither declared nor named as not secret with its reason. **Limit**: that test reads path parameters only. A secret that a future route would carry in its query string is not detected: whoever adds such a route declares its `query` names in `SECRET_ROUTES`. An address buried in a value other than `next`, or encoded more than once in a Referer, is not recognised either. | `src/housecairn/core/log_redaction.py`, `src/housecairn/core/gunicorn_logging.py`, `tests/test_secret_urls_in_logs.py`, `tests/test_log_redaction.py`, [ADR 0052](../adr/0052-calendar-and-secret-ics-feeds.md) |
| Passwords, one-time codes, API and app tokens, the client secret of a sign-in provider, the SMTP password, notification addresses | Not by a filter: no logging call is given them. A failed delivery logs the class of the error (`type(exc).__name__`), a provider whose secret cannot be read logs its identifier, and the audit log never holds them (see below). | The logging calls of `src/housecairn/` |

What is **not** removed:

- **The first-account code.** While the instance has no administrator, the entry point writes a one-time code in the log, on purpose: reading the log is the proof that you operate the server ([ADR 0056](../adr/0056-first-administrator-on-a-web-screen.md)). The code is random, stored as a digest, works once and expires; a new one is written at each start.
- **The client address and the browser** of every request, in the gunicorn access line. The address is that of the peer that connected, which behind a reverse proxy is the proxy.
- **Other query strings.** The query string of a request is written as it is, except for the callback of a sign-in provider: no other route of the application takes a secret there (an API token in a query string is refused).
- **Logs written before this masking.** Releases before this one wrote the links of invitations, email confirmation and password reset in clear, in the access line and in the `django.request` warning of a 4xx answer. Such a log may hold an invitation that still works: revoke the pending invitations and send them again, or wait for them to expire, and delete or restrict the old logs.
- **What the reverse proxy writes.** It sees the whole address, secrets included, and writes the Referer in nginx's `combined` format ([Reverse proxy](../administration/reverse-proxy.md#logs-and-the-addresses-that-carry-a-secret)).

### Retention of the process log

HouseCairn does not rotate, expire or ship its process log, and `compose.yaml` sets no logging driver or limit. How long a line is kept, who reads it and how it is erased depend on the container runtime and on the log collector the operator uses. Set a size or time limit on the runtime, and treat the log as a place where the first-account code, client addresses and the paths of requests can be found.

## Audit log

Each entry has a date, a scope, an action code, the person who acted, the person concerned, and a small `detail`. The `detail` may only hold the keys `role`, `previous_role`, `provider`, `count`, `by`, `fields`, `format`, `setting`, `old`, `new`, `title`, `kind` and `domain`: a role, a provider identifier, a number, the **names** of the fields that changed, the version of an archive, or the title a person gave to a room, a task or a project (cut at 120 characters). Writing any other key raises an error (`src/housecairn/audit/services.py`). An entry never carries a note, a cost, a file, a file name, a password, a code, a token or an email address; an entry that records a change lists the fields that changed, never their values.

One exception is intended: the entries of the **instance** scope that record a change of a setting or of a sign-in provider (`settings.changed`, `provider.changed`) keep the old and the new value, cut at 200 characters, because the administrator needs to see what was changed. A secret setting is recorded as changed, without value (`settings.secret_changed`, `provider.secret_changed`).

| | Home | Instance | Account |
| --- | --- | --- | --- |
| Read by | The owners of the home, on the **Home audit log** tab (`/h/<home id>/audit/`) and through `GET /api/v1/homes/<id>/audit/` (signed in, not with an API token). | The administrators of the instance, on **Instance audit log** and through `GET /api/v1/instance/audit/`. | The person alone, on **Account activity** (`/me/activity/`). No other member of a home and no administrator can read it. It has no API route. |
| About | The content and the household of one home. | Accounts, invitations to the instance, sign-in providers, settings, tokens. Never the content of a home. | Sign-ins, second factors, passkeys and password of one account. |
| Retention | As long as the home: deleting the home deletes its entries at once. No expiry. | As long as the instance. No expiry. An entry loses the reference to a deleted person and keeps the rest. | As long as the account: deleting the account deletes its entries. No expiry. |
| Failed sign-ins | Not recorded. | The refused sign-ins for an address without an account are one entry per hour with a count; the address is not kept. | A wrong password and a wrong second-factor code are one entry per hour (and per type of factor) with a count, at the time of the first. Attempts refused by the rate limit are not counted. |

The log has **no purge**: no setting, command or task removes entries by age ([ADR 0023](../adr/0023-audit-log-export-erasure-and-email-alerts.md), [ADR 0097](../adr/0097-account-scope-of-the-audit-log.md)). Entries leave the database only with their home or their account, or with the database itself. A backup of the database holds the whole table, so deleted homes stay in it until the backup expires ([Data and backups](../administration/backup.md)).

**Export.** The archive that an owner exports (and the CSV files) does not contain the entries of the audit log: it holds the data of the home, not its log. Making the export is itself an entry, `home.exported`, and a restore writes `home.restored` or `home.copied` into the home it creates; the entries of the source are not carried over.

### Audit actions

Every action code the application can write is listed here. A test (`tests/test_audit_log_inventory.py`) compares this table with the registry in `src/housecairn/audit/labels.py`: an action in the code and not here, or here and not in the code, fails the build.

The sentence shown for an entry is the one of `labels.py`. A sign-in with a second factor shows a longer sentence (`signin.password`, `signin.sso` and `signin.other` with a `kind`); that is one action, not another code.

| Action | Scope | What it records |
| --- | --- | --- |
| `home.created` | home | The home was created, and by whom. |
| `member.role_changed` | home | A member's role changed: the person, the previous role and the new one. |
| `member.removed` | home | A member was removed: the person. |
| `member.left` | home | A member left the home: the person. |
| `ownership.transferred` | home | Ownership was handed to another member: the new owner. |
| `invitation.sent` | home | An invitation was sent: the role. The invited address is not kept. |
| `invitation.resent` | home | An invitation was sent again. |
| `invitation.revoked` | home | An invitation was revoked. |
| `invitation.accepted` | home | An invitation was accepted: the role. |
| `sso.required` | home | Sign-in through a provider was required: the provider identifier. |
| `sso.lifted` | home | The sign-in requirement was removed. |
| `second_factor.required` | home | A second factor was required of the members. |
| `second_factor.lifted` | home | The second-factor requirement was removed. |
| `home.exported` | home | The home was exported: the version of the archive, and whether the worker made it in the background. |
| `home.logbook` | home | A [logbook](../screens/logbook.md) was made as a PDF: its use, and whether it holds the names, contacts, amounts, notes and photos (`personal`) or leaves them out (`masked`). |
| `home.archived` | home | The home was archived. |
| `home.unarchived` | home | The home was brought back from the archive. |
| `home.restored` | home | The home was restored from an archive: the version of the archive. |
| `home.copied` | home | The home was restored as a copy of an archive: the version of the archive. |
| `home.imported` | home | Tables were imported from CSV files: the number of rows and the names of the tables. |
| `room.created` | home | A room was added: its title. |
| `room.updated` | home | A room changed: its title and the names of the changed fields. |
| `room.deleted` | home | A room was deleted: its title. |
| `item.created` | home | An item was added: its title. |
| `item.updated` | home | An item changed: its title and the names of the changed fields. |
| `item.deleted` | home | An item was deleted: its title. |
| `item.replaced` | home | An item was replaced by a new one and retired: its title. |
| `diagnostic.created` | home | A property diagnostic was added: its title. |
| `diagnostic.updated` | home | A property diagnostic changed: its title and the names of the changed fields. |
| `diagnostic.deleted` | home | A property diagnostic was deleted: its title. |
| `contractor.created` | home | A contractor was added: its title. |
| `contractor.updated` | home | A contractor changed: its title and the names of the changed fields. |
| `contractor.deleted` | home | A contractor was deleted: its title. |
| `task.created` | home | A task was added: its title. |
| `task.updated` | home | A task changed: its title and the names of the changed fields. |
| `task.deleted` | home | A task was deleted: its title. |
| `occurrence.done` | home | A task was marked done from the mobile app: its title. |
| `occurrence.skipped` | home | A task was skipped from the mobile app: its title. |
| `photo.added` | home | A photo was added to a room or an item: the title of the room or item and which of the two. |
| `photo.deleted` | home | A photo was deleted from a room or an item: the same. |
| `attachment.added` | home | A file was added to a task: the title of the task, not the name of the file. |
| `attachment.deleted` | home | A file was deleted from a task: the title of the task. |
| `paperless.turned_on` | home | A manager turned on the documents from Paperless-ngx. The address of Paperless is not kept in the log. |
| `paperless.turned_off` | home | A manager turned them off. |
| `calendar.feed_created` | home or instance | A calendar feed was created: whether it covers one home or all of them. Home scope for a feed of one home, instance scope for the combined feed. The address is not kept. |
| `calendar.feed_regenerated` | home or instance | A calendar feed was given a new address: the same. |
| `calendar.feed_revoked` | home or instance | A calendar feed was revoked: the same. |
| `label.revoked` | home | A QR label was revoked: the name of the label. |
| `label.regenerated` | home | A QR label was replaced by a new one: the name of the label. |
| `report.created` | home | A problem was reported: its title. |
| `report.converted` | home | A report was made into a task: its title. |
| `report.closed` | home | A report was closed: its title and how it was resolved. |
| `project.created` | home | A project was added: its title. |
| `project.updated` | home | A project changed: its title and the names of the changed fields. |
| `project.deleted` | home | A project was deleted: its title. |
| `project.received` | home | The reception of the works of a project was recorded or corrected: the title of the project, not the insurer. |
| `project.reception_removed` | home | The reception of the works of a project was taken back: the title of the project. |
| `project.from_template` | home | A project was made from a template (moving in, preparing a sale): its title. |
| `project.task_added` | home | A task was put in a project: the title of the project. |
| `project.task_removed` | home | A task was taken out of a project: the title of the project. |
| `budget_line.created` | home | A budget line was added to a project: the title of the project, not the amount. |
| `budget_line.updated` | home | A budget line changed: the title of the project and the names of the changed fields. |
| `budget_line.deleted` | home | A budget line was deleted: the title of the project. |
| `quote.created` | home | A quote was added to a project: the title of the project. |
| `quote.updated` | home | A quote changed: the title of the project and the names of the changed fields. |
| `quote.accepted` | home | A quote was accepted: the title of the project. |
| `quote.deleted` | home | A quote was deleted: the title of the project. |
| `project_file.added` | home | A file was added to a project: the title of the project, not the name of the file. |
| `project_file.deleted` | home | A file was deleted from a project: the title of the project. |
| `project_link.added` | home | A link was added to a project: the title of the project and the domain of the link, not the address. |
| `project_link.deleted` | home | A link was deleted from a project: the same. |
| `article.created` | home | A stock article was added: its title. |
| `article.updated` | home | A stock article changed: its title and the names of the changed fields. |
| `article.deleted` | home | A stock article was deleted: its title. |
| `supplier.created` | home | A supplier was added: its title. |
| `supplier.updated` | home | A supplier changed: its title and the names of the changed fields. |
| `supplier.deleted` | home | A supplier was deleted: its title. |
| `envelope.set` | home | The annual envelope of a year was set: the year, not the amount. |
| `instance_invitation.sent` | instance | An invitation to the instance was sent, and by whom. The address is not kept. |
| `instance_invitation.resent` | instance | An invitation to the instance was sent again. |
| `instance_invitation.revoked` | instance | An invitation to the instance was revoked. |
| `instance_invitation.accepted` | instance | An invitation to the instance was accepted, and by whom. |
| `apitoken.created` | instance | An API token was created: the name the person gave it, never the token. |
| `apitoken.revoked` | instance | An API token was revoked: its name, and the owner when someone else revoked it. |
| `appconnection.created` | instance | A phone was connected to an account: the name of the connection. |
| `appconnection.changed` | instance | A connected phone changed: its name. |
| `appconnection.revoked` | instance | A connected phone was revoked: its name. |
| `account.created` | instance | An account was created, whatever the way, and by whom (the new account): the way only (`by`): `signup` (open sign-up), `oidc` (a sign-in provider), `setup_screen`, `instance_invitation`, `home_invitation`, `demo` (the reset of a demonstration instance), `command` (no web screen: `manage.py createsuperuser`, a shell). No address and no name. |
| `account.email_verified` | instance | An address was marked verified from the server (`manage.py verify_email`): the account. |
| `account.email_primary` | instance | An address was made the primary one from the server: the account. |
| `account.deleted` | instance | An account was deleted by its holder (`by`). |
| `instance.first_admin_created` | instance | The first administrator was created on the setup screen. |
| `home.deleted` | instance | A home was deleted, without its name or identifier, and by whom. |
| `homes.unlocked` | instance | The administrator removed the sign-in requirement from homes whose provider is gone: how many. |
| `settings.changed` | instance | A setting changed: its key, the old value and the new one, cut at 200 characters. |
| `settings.secret_changed` | instance | A secret setting changed: its key, never the value. |
| `settings.reset` | instance | A setting went back to its default: its key. |
| `provider.created` | instance | A sign-in provider was added: its identifier. |
| `provider.changed` | instance | A field of a provider changed: its identifier, the field, the old and the new value. |
| `provider.secret_changed` | instance | The client secret of a provider changed: its identifier, never the secret. |
| `provider.secret_cleared` | instance | The client secret of a provider was cleared because its issuer changed: its identifier. |
| `provider.deleted` | instance | A provider was deleted: its identifier. |
| `admin.user_changed` | instance | An account was changed in the administration site: the names of the changed fields, never their values. |
| `admin.user_deleted` | instance | An account was deleted in the administration site (`by`). |
| `signin.failed_unknown` | instance | Sign-ins refused in an hour for addresses without an account: a count, no address. |
| `signin.password` | account | A sign-in with the password. |
| `signin.passkey` | account | A sign-in with a passkey. |
| `signin.sso` | account | A sign-in through a provider: its identifier. |
| `signin.other` | account | A sign-in by another way, or by a new account signed in at once. |
| `signin.failed` | account | Sign-ins refused for a wrong password, counted by the hour. |
| `signin.code_failed` | account | Sign-ins refused for a wrong second-factor code, counted by the hour, per type of factor. |
| `signout` | account | A sign-out. |
| `mfa.totp_added` | account | An authenticator app was added. |
| `mfa.totp_removed` | account | An authenticator app was removed. |
| `mfa.recovery_codes_created` | account | Recovery codes were created. |
| `mfa.recovery_codes_regenerated` | account | Recovery codes were replaced by new ones. |
| `mfa.recovery_codes_removed` | account | Recovery codes were removed. |
| `passkey.added` | account | A passkey was added. |
| `passkey.removed` | account | A passkey was removed. |
| `password.changed` | account | The password was changed. |
| `password.set` | account | A password was set on an account that had none. |
| `password.reset` | account | The password was reset from the email link. |
| `appconnection.expired` | account | A connected phone was signed out because its sign-in reached the absolute limit (90 days by default, `HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS`): its name and the number of days. Written once per expired connection, with no actor. |

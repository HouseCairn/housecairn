# Threat model

This page lists what HouseCairn protects, from whom, at which boundaries, and the
countermeasure that exists in the code for each threat, with where it lives. A
threat without a countermeasure is written as an accepted risk, at the end. The
threats are grouped by boundary and tagged with the STRIDE category they belong
to: **S**poofing, **T**ampering, **R**epudiation, **I**nformation disclosure,
**D**enial of service, **E**levation of privilege.

It describes the application as it is in this version. The state of each
requirement of the OWASP ASVS is in the [ASVS checklist](asvs.md), the keys and
algorithms in [Cryptography](cryptography.md), the kinds of data in
[Data](data.md).

## Assets

| Asset | What it is |
| --- | --- |
| Accounts | Email address, display name, password digest, second factors (TOTP, recovery codes, passkeys), links to sign-in providers, sessions. |
| Data of a home | Rooms, items, tasks and their history, stock, projects, quotes, budget, reports, photos and attached files. |
| Secrets of the instance | `SECRET_KEY`, the SMTP password, the client secrets of sign-in providers, the addresses of notification channels, the Web Push private key. |
| Credentials of people | API tokens, OAuth access and refresh tokens of the mobile app, calendar feed addresses, invitation links, QR label codes. |
| Archives | Exports of a home and backups of the instance. |

## Actors

| Actor | Can | Trust |
| --- | --- | --- |
| Visitor | Reach the sign-in, sign-up (if open), invitation and public pages. | None. |
| Read-only member | Read the data of the homes they belong to. | Their homes, read only. |
| Member | Read and change the data of their homes. | Their homes. |
| Owner | Manage members, invitations, export, restore, delete a home. | Their homes. |
| Member of another home | Everything above, in another home of the same instance. | None on this home. |
| Instance administrator | Instance settings, sign-in providers, accounts (switch off, delete); no content of the homes in the interface ([ADR 0022](../adr/0022-instance-administrator-without-content.md)). | The instance, not the homes. |
| Third-party tool that pushes | Post events with an `events` token, read or write with a scoped token (Home Assistant integration). | The scopes and homes of its token. |
| Network neighbour | Watch or change traffic on the local network, reach the container port. | None. |
| Supply-chain attacker | Tamper with a dependency, an action of CI or the published image. | None. |

## Trust boundaries

1. The browser and the web application.
2. The API and its tokens.
3. The mobile app and OAuth.
4. Incoming events (the push of other tools).
5. Outgoing calls of the server.
6. Home Assistant.
7. The container image and CI.

### 1. Browser

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| Password guessing, credential stuffing | S | Rate limits of sign-in, sign-up and password reset; minimum length 12, common password list and words tied to the instance or the account refused ([Password policy](../administration/passwords.md)); second factors and passkeys. | `src/housecairn/settings.py` (`AUTH_PASSWORD_VALIDATORS`, `MFA_*`), `src/housecairn/instance/ratelimits.py`, [ADR 0025](../adr/0025-rate-limit-counters-and-workers.md) |
| Bots on open sign-up | S, D | Proof of work on the sign-up page, allowed and blocked domains, mandatory email verification. | `src/housecairn/accounts/services.py`, [ADR 0024](../adr/0024-open-sign-up-and-anti-robot-check.md) |
| Stolen session cookie | S, I | `Secure`, `HttpOnly`, `SameSite=Lax` cookies, named `__Host-` at the root of a host name over HTTPS ([ADR 0099](../adr/0099-host-prefix-of-the-cookies.md)), HSTS, idle and absolute session limits, list and end of sessions. | `src/housecairn/settings.py`, `src/housecairn/accounts/sessions.py`, [ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md) |
| Cross-site request forgery | T | Django's CSRF middleware on every form and on the API used with a session. | `src/housecairn/settings.py` (`MIDDLEWARE`) |
| Script injection | T, E | Templates escape by default; a Content Security Policy without inline script or style and without other origins. | [ADR 0011](../adr/0011-no-external-resources-and-csp.md), `src/housecairn/settings.py` (`CONTENT_SECURITY_POLICY`) |
| Clickjacking | T | `X-Frame-Options: DENY` and `frame-ancestors 'none'`, same origin only if the administrator allows it. | `src/housecairn/settings.py` (`X_FRAME_OPTIONS`), [ADR 0055](../adr/0055-serving-under-a-path-prefix.md) |
| Reading another home | I, E | Every query goes through the homes of the person; another home answers 404, never 403. | `src/housecairn/homes/scoping.py`, [ADR 0006](../adr/0006-home-scoping.md) |
| A read-only member writes | E | Write views and services check the role. | `src/housecairn/homes/services.py` (`can_write`), [ADR 0020](../adr/0020-household-roles-and-invitations.md) |
| A malicious file | T, E | Size limit, type read from the content, name from an identifier, metadata removed from photos, archives checked before they are unpacked. | `src/housecairn/core/middleware.py`, `src/housecairn/tasks/files.py`, `src/housecairn/rooms/files.py`, [ADR 0030](../adr/0030-photo-storage-and-processing.md) |
| Forged forwarding headers | S | `X-Forwarded-*` are read only from the addresses in `HOUSECAIRN_FORWARDED_ALLOW_IPS`, removed otherwise; `Host` is checked against `ALLOWED_HOSTS`. | `src/housecairn/core/proxy.py`, [ADR 0012](../adr/0012-configuration-and-security-defaults.md) |
| Denying a change | R | Audit log of each home and of the instance. | `src/housecairn/audit/`, [ADR 0023](../adr/0023-audit-log-export-erasure-and-email-alerts.md), [ADR 0045](../adr/0045-generic-lists-with-other-tabs-and-audit-of-content.md) |

### 2. API and tokens

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| A stolen token | S, I | Tokens are stored as SHA-256 digests, expire, are bound to scopes and homes, and can be revoked. | `src/housecairn/apitokens/services.py`, `src/housecairn/apitokens/models.py`, [ADR 0007](../adr/0007-authentication-and-api-tokens.md) |
| A token used beyond its scope | E | Every view declares the scope it needs; a missing scope answers 403. | `src/housecairn/apitokens/permissions.py` |
| A token used where a home requires a provider | E | A token of a home that requires a sign-in provider follows that rule. | [ADR 0057](../adr/0057-api-tokens-of-a-home-that-requires-a-provider.md) |
| Mass assignment | T | Serializers list their fields; identifiers and owners are set by the server. | `src/housecairn/*/api.py`, [ADR 0003](../adr/0003-web-api-parity.md) |
| Flooding | D | Pagination of at most 200 objects a page, request size limits. | `src/housecairn/core/pagination.py`, `src/housecairn/core/middleware.py` |

### 3. Mobile app and OAuth

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| Interception of the authorization code | S | PKCE required with S256, a code valid 60 seconds and once, redirect URI matched exactly on the app scheme. | `src/housecairn/settings.py` (`OAUTH2_PROVIDER`), [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) |
| A stolen refresh token | S | Refresh tokens rotate at each use; reuse of an old one revokes the family; tokens stored as digests; the sign-in ends 90 days after the consent, whatever the rotations (ADR 0100). | `src/housecairn/apitokens/oauth.py`, `src/housecairn/settings.py` |
| A connection used outside the sync API | E | A connection opens the sync API of its homes only. | `src/housecairn/apitokens/permissions.py` (`CredentialFitsView`) |
| A lost phone | S, I | The person sees and ends the connected apps of their account. | `src/housecairn/apitokens/connections.py`, `tests/test_connected_apps.py` |

### 4. Incoming events

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| Forged events | S | An event comes with an `events` token of the home, which can post events and read nothing. | `src/housecairn/events/api.py`, `src/housecairn/apitokens/permissions.py` |
| Oversized or flooding payloads | D | A payload is at most 16 KB. | `src/housecairn/settings.py` (`HOUSECAIRN_EVENT_PAYLOAD_MAX_BYTES`), `src/housecairn/events/` |
| A token leaked through an export | I | The export keeps the events without the token they came with. | `src/housecairn/events/services.py` |

### 5. Outgoing calls

The server calls out only for what an administrator or a person configured:
notifications, Web Push, sign-in providers, link previews and the barcode
lookup.

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| Server-side request forgery to the local network or a cloud metadata service | I, E | Loopback, link-local, reserved and metadata addresses refused; private networks refused for notifications unless allowed, always for link previews; the name is resolved once and the connection goes to the checked address. | `src/housecairn/core/netguard.py`, [ADR 0059](../adr/0059-notifications-refuse-private-networks.md), [ADR 0050](../adr/0050-projects-quotes-and-budget-lines.md) |
| Redirects to forbidden hosts or ports | I | Each hop is checked again, ports 80 and 443 only, a maximum number of redirects. | `src/housecairn/core/netguard.py` |
| A slow or huge answer | D | A deadline for the whole call, a body read up to a maximum, no decompression; slow calls run in the worker. | `src/housecairn/core/netguard.py`, [ADR 0070](../adr/0070-slow-network-calls-in-the-background.md) |
| A notification address leaked | I | Channel addresses are encrypted at rest and never shown or logged. | `src/housecairn/notifications/outbound.py`, `src/housecairn/instance/crypto.py` |
| Data sent to a third party unasked | I | No telemetry; every outgoing feature is off until configured. | [ADR 0011](../adr/0011-no-external-resources-and-csp.md), [ADR 0083](../adr/0083-barcode-lookup.md) |

### 6. Home Assistant

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| HouseCairn holding a Home Assistant token, which carries every right of its user | E | HouseCairn holds no Home Assistant token: Home Assistant calls HouseCairn with a HouseCairn token of the scopes it needs. | [Integrations](../integrations/index.md) |
| A forged prefix header from Ingress | S, T | The prefix header is off unless named, and read only from the trusted proxies. | `src/housecairn/core/prefix.py`, `src/housecairn/core/proxy.py`, [ADR 0055](../adr/0055-serving-under-a-path-prefix.md) |
| Framing by another origin | T | Framing is allowed for the same origin only, and only when the administrator turns it on. | `src/housecairn/settings.py` (`HOUSECAIRN_ALLOW_SAME_ORIGIN_FRAMING`) |

### 7. Image and CI

| Threat | STRIDE | Countermeasure | Where |
| --- | --- | --- | --- |
| A tampered dependency | T | Locked dependencies with hashes (`uv.lock`), dependency review on pull requests, updates proposed after a 7-day cooldown. | [ADR 0014](../adr/0014-continuous-integration-and-supply-chain.md), `.github/workflows/dependency-review.yml`, `.github/dependabot.yml` |
| A tampered workflow | T, E | Actions pinned by full commit SHA, read-only `GITHUB_TOKEN` by default, workflows checked by zizmor. | `.github/workflows/zizmor.yml`, [ADR 0014](../adr/0014-continuous-integration-and-supply-chain.md) |
| A tampered image | T | Base images pinned by digest; the published image carries signed provenance and an SBOM, which you can check. | `Dockerfile`, `.github/workflows/image.yml`, [ADR 0015](../adr/0015-container-image-and-publication.md), [Verify the image](verify-image.md) |
| A known vulnerability in the image | E | The image is scanned; fixable high and critical flaws fail the build. | `.github/workflows/image-scan.yml`, `.github/workflows/image.yml` |
| A compromised container | E | Unprivileged user, read-only file system, no Linux capability. | `Dockerfile`, `compose.yaml` |

## Accepted risks

These risks are known and accepted in this version. Each says why.

- **The operator of the server reads everything.** Whoever has the database, the
  volume or the `SECRET_KEY` reads every home. The instance administrator has no
  content in the interface ([ADR 0022](../adr/0022-instance-administrator-without-content.md)),
  but HouseCairn is self-hosted: the person who runs the server is trusted.
- **Some secrets are in addresses.** A calendar feed address and an invitation
  link carry their secret, because a calendar application or an email can carry
  nothing else ([ADR 0052](../adr/0052-calendar-and-secret-ics-feeds.md),
  [ADR 0020](../adr/0020-household-roles-and-invitations.md)). They are long and
  random, stored as SHA-256 digests, revocable, and masked in the logs of the
  application (`src/housecairn/core/log_redaction.py`, [Logs](logging.md)). The
  masking covers the declared routes only. Logs written by earlier releases, and the
  logs of the reverse proxy, may still hold links that work: revoke pending
  invitations and restrict or delete the old logs.
- **TLS is the reverse proxy's.** HouseCairn speaks plain HTTP to its reverse
  proxy, which terminates TLS ([Reverse proxy](../administration/reverse-proxy.md)).
  The link between them must stay on the same host or a trusted network.
- **Rate limits can be per process.** With the default in-memory cache, each web
  process counts alone, so a limit is up to that many times looser
  ([ADR 0025](../adr/0025-rate-limit-counters-and-workers.md)); a shared cache
  makes it exact.
- **Uploaded files are not scanned for malware.** They are stored under an
  identifier, outside any public address, and served only to the members of
  their home.
- **A generated secret key lives in the data volume.** Without `SECRET_KEY` in the
  environment, the key is written to `/data/secret_key` (mode 600). Backups leave
  it out ([ADR 0060](../adr/0060-secret-key-apart-from-the-backups.md)), but whoever
  copies the volume has it: set `SECRET_KEY` in the environment.

# ASVS checklist

The [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) (ASVS) 5.0.0, Levels 1 and 2, is the security checklist of HouseCairn 1.0. This page gives the state of each of its requirements in this version, with the evidence in the code, a test or an architecture decision record, and what is missing when a requirement is not met.

The requirements are those of the official release of the standard (tag `v5.0.0_release` of the [OWASP/ASVS](https://github.com/OWASP/ASVS) repository); their text is there. A status is one of:

- **met**: verified in the code or by a test;
- **partial**: part of the requirement holds, the remark says what is missing;
- **not met**: the requirement does not hold yet;
- **not applicable**: the application has no such feature.

The threats behind these requirements are in the [threat model](threat-model.md).

## Summary

| Status | Requirements |
| --- | --- |
| met | 144 |
| partial | 74 |
| not met | 1 |
| not applicable | 34 |
| Total | 253 |

## V1 Encoding and Sanitization

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V1.1.1 | 2 | partial | `src/housecairn/settings.py` | Decoding is left to Django and DRF, which decode each request once; no dedicated review of double decoding was found. |
| V1.1.2 | 2 | met | `src/housecairn/tasks/markup.py`, `tests/test_tasks_markup.py`, `tests/test_tasks_files.py` | Django templates escape at render time and the API renders JSON only. |
| V1.2.1 | 1 | met | `src/housecairn/tasks/markup.py`, `src/housecairn/guide/terms.py`, `tests/test_tasks_markup.py` | Autoescaping templates, format_html for built markup, and fixed file names in headers. |
| V1.2.2 | 1 | met | `src/housecairn/tasks/markup.py`, `src/housecairn/projects/links.py`, `src/housecairn/core/redirects.py`, `tests/test_redirects.py`, `tests/test_tasks_markup.py` | URLs are built with reverse and urlencode; user links keep http and https only. |
| V1.2.3 | 1 | met | `src/housecairn/settings.py`, `tests/test_security.py` | No inline script is allowed by the CSP and JSON is produced by DRF's renderer. |
| V1.2.4 | 1 | met | `src/housecairn/core/services.py`, `src/housecairn/instance/management/commands/backup_instance.py` | Queries go through the Django ORM; raw SQL uses fixed statements and a quoted database name. |
| V1.2.5 | 1 | met | `src/housecairn/entrypoint.py`, `src/housecairn/instance/management/commands/backup_instance.py`, `src/housecairn/instance/management/commands/restore_instance.py` | Processes are started with fixed argument lists, never through a shell. |
| V1.2.6 | 2 | not applicable |  | The application has no LDAP integration. |
| V1.2.7 | 2 | not applicable |  | The application runs no XPath queries. |
| V1.2.8 | 2 | not applicable |  | The application uses no LaTeX processor. |
| V1.2.9 | 2 | met | `src/housecairn/homes/restore.py` | No regular expression is built from user input; the one built from names uses re.escape. |
| V1.3.1 | 1 | not applicable | `src/housecairn/tasks/markup.py` | There is no WYSIWYG or HTML input; procedures are Markdown with raw HTML disabled. |
| V1.3.2 | 1 | met | `src/housecairn/settings.py`, `tests/test_security.py` | No eval of user input; the CSP forbids unsafe-eval and inline scripts. |
| V1.3.3 | 2 | met | `src/housecairn/tasks/files.py`, `tests/test_control_characters.py` | Control and format characters are removed and lengths are bounded before names reach logs, disk or headers. |
| V1.3.4 | 2 | met | `tests/test_photos.py`, `src/housecairn/labels/qr.py` | Uploaded SVG is refused; the only SVG served is built by the application from integers. |
| V1.3.5 | 2 | met | `src/housecairn/tasks/markup.py`, `tests/test_tasks_markup.py`, [ADR 0031](../adr/0031-tasks-occurrences-and-recurrence.md) | Markdown is rendered with raw HTML and images disabled and only http or https links. |
| V1.3.6 | 2 | met | `src/housecairn/core/netguard.py`, `tests/test_netguard.py`, [ADR 0059](../adr/0059-notifications-refuse-private-networks.md) | Outgoing calls allow only http and https, web ports and public addresses, checked again at each redirect. |
| V1.3.7 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/notifications/outbound.py`, [ADR 0064](../adr/0064-every-apprise-service-with-a-fixed-format.md) | Templates come from the code base only; notification formats are fixed. |
| V1.3.8 | 2 | not applicable |  | JNDI is a Java feature; the application is written in Python. |
| V1.3.9 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/calendar/ics.py`, `src/housecairn/core/middleware.py`, `src/housecairn/notifications/services.py`, `src/housecairn/notifications/devices.py`, [ADR 0025](../adr/0025-rate-limit-counters-and-workers.md) | The cache holds the rate limit counters, the calendar feed renders, the used form tokens, the counters of notification tests and the used TOTP codes. Every key is a constant prefix set in the code followed by a SHA-256 digest, a user id, an IP address or a time slot, except two that hold a client value: the form token, cut to 64 characters, and the TOTP code, without punctuation or spaces. With memcached, Django refuses a key that holds a space or a control character, so no value can add a command. |
| V1.3.10 | 2 | met | `src/housecairn/homes/exports.py` | Format strings are constants of the code; user values are only passed as arguments. |
| V1.3.11 | 2 | met | `src/housecairn/instance/mail.py` | Mail is sent through Django, which refuses line breaks in headers. |
| V1.4.1 | 2 | not applicable |  | The application is written in Python, a memory-safe language. |
| V1.4.2 | 2 | partial | `tests/test_decimal_fields.py` | Python integers do not overflow and model fields bound values, but no systematic range review was found. |
| V1.4.3 | 2 | not applicable |  | Memory is managed by the Python runtime. |
| V1.5.1 | 1 | not applicable | `src/housecairn/tasks/files.py` | No XML is parsed; office files are recognized by the names of their zip entries only. |
| V1.5.2 | 2 | met | `src/housecairn/homes/restore.py`, `tests/test_restore_security.py` | Untrusted data is read as JSON only and restored values are checked field by field. |

## V2 Validation and Business Logic

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V2.1.1 | 1 | partial | [ADR 0030](../adr/0030-photo-storage-and-processing.md), [ADR 0034](../adr/0034-task-attachments.md), [ADR 0048](../adr/0048-export-format-and-restore.md) | Validation rules are documented per feature in ADRs, not in one document of input rules. |
| V2.1.2 | 2 | partial | [ADR 0006](../adr/0006-home-scoping.md), [ADR 0069](../adr/0069-restore-as-a-copy-with-new-identifiers.md) | Consistency rules such as same-home references are documented in ADRs, without a complete list. |
| V2.1.3 | 2 | met | [ADR 0042](../adr/0042-rate-limits-quotas-language-and-instance-name.md), [ADR 0025](../adr/0025-rate-limit-counters-and-workers.md), [ADR 0030](../adr/0030-photo-storage-and-processing.md) | Rate limits per address and per person and quotas per home are documented with their defaults. |
| V2.2.1 | 1 | met | `src/housecairn/tasks/files.py`, `src/housecairn/projects/links.py`, `tests/test_instance_limits.py`, `tests/test_decimal_fields.py` | Forms and serializers validate against allow lists, ranges and formats on the server. |
| V2.2.2 | 1 | met | [ADR 0002](../adr/0002-single-service-layer.md), [ADR 0003](../adr/0003-web-api-parity.md), `src/housecairn/homes/services.py` | Validation lives in a single service layer shared by the web and the API. |
| V2.2.3 | 2 | met | `tests/test_restore_security.py`, `tests/test_tasks_files.py` | References across homes or to another task's occurrence are refused. |
| V2.3.1 | 1 | met | `tests/test_admin_login.py`, `tests/test_signup.py`, `tests/test_setup_screen.py` | Sign-in stages, sign-up challenges and the setup code must be completed in order and once. |
| V2.3.2 | 2 | met | `src/housecairn/homes/quotas.py`, `src/housecairn/instance/ratelimits.py`, `tests/test_instance_limits.py` |  |
| V2.3.3 | 2 | met | `src/housecairn/accounts/services.py`, `tests/test_tasks_files.py` | Business operations run in database transactions and files are erased only after commit. |
| V2.3.4 | 2 | met | `src/housecairn/stock/services.py`, `src/housecairn/accounts/services.py`, `tests/test_oidc_signup.py`, `tests/test_setup_screen.py` | Rows are locked with select_for_update and races are covered by tests. |
| V2.4.1 | 2 | partial | `src/housecairn/instance/ratelimits.py`, `src/housecairn/accounts/antibot.py`, `src/housecairn/homes/quotas.py`, [ADR 0042](../adr/0042-rate-limits-quotas-language-and-instance-name.md) | Sign-in, sign-up, invitations and some endpoints are rate limited and files have quotas; the API has no general throttle. |

## V3 Web Frontend Security

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V3.2.1 | 1 | met | `src/housecairn/tasks/files.py`, `tests/test_tasks_files.py`, `tests/test_photos.py` | Files are served with a fixed type, Content-Disposition and nosniff; text is never served as a page. |
| V3.2.2 | 1 | met | `src/housecairn/static/js/copy-secret.js`, `tests/test_security.py` | Scripts write text with textContent; HTML fragments come escaped from the server. |
| V3.3.1 | 1 | partial | `src/housecairn/settings.py`, `src/housecairn/core/cookies.py`, `tests/test_host_cookies.py`, [ADR 0099](../adr/0099-host-prefix-of-the-cookies.md) | Every cookie is Secure by default, the language cookie included (it follows the session cookie). `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` can be turned off for plain HTTP, and under a URL prefix or over plain HTTP the cookies keep plain names, with neither the `__Host-` nor the `__Secure-` prefix. |
| V3.3.2 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/accounts/middleware.py` | Session, CSRF and device cookies are SameSite=Lax; the language cookie carries no secret. |
| V3.3.3 | 2 | partial | `src/housecairn/core/cookies.py`, `src/housecairn/settings.py`, `tests/test_host_cookies.py`, [ADR 0099](../adr/0099-host-prefix-of-the-cookies.md) | At the root of a host name over HTTPS, the session, CSRF, language, known-device and messages cookies are named `__Host-<name>`, and none sets a `Domain`. The prefix is not applied when the instance is served under a URL prefix (`HOUSECAIRN_URL_PREFIX`, or a prefix header such as Home Assistant's Ingress) or over plain HTTP (`DEBUG`, or Secure turned off): a browser drops a `__Host-` cookie there, so the plain names stay and a sibling host can set them. |
| V3.3.4 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/accounts/middleware.py` | Session, CSRF and device cookies are HttpOnly. |
| V3.4.1 | 1 | partial | `src/housecairn/settings.py`, [ADR 0012](../adr/0012-configuration-and-security-defaults.md) | HSTS lasts one year by default, but includeSubDomains is opt-in. |
| V3.4.2 | 1 | not applicable | `src/housecairn/settings.py` | The application sends no CORS header, so browsers keep refusing cross-origin reads. |
| V3.4.3 | 2 | met | `src/housecairn/settings.py`, `tests/test_security.py`, [ADR 0011](../adr/0011-no-external-resources-and-csp.md) |  |
| V3.4.4 | 2 | met | `src/housecairn/settings.py`, `tests/test_security.py` |  |
| V3.4.5 | 2 | met | `src/housecairn/settings.py`, `tests/test_referrer_policy.py`, [ADR 0076](../adr/0076-referrer-policy-in-the-page.md) |  |
| V3.4.6 | 2 | met | `src/housecairn/settings.py`, `tests/test_ingress_app.py`, [ADR 0055](../adr/0055-serving-under-a-path-prefix.md) | frame-ancestors is none by default, or self when same-origin framing is enabled. |
| V3.5.1 | 1 | met | `src/housecairn/settings.py` | Django's CSRF check applies to forms and session API calls; tokens are sent in a header, not a cookie. |
| V3.5.2 | 1 | not applicable |  | Protection relies on CSRF tokens and bearer headers, not on CORS preflight. |
| V3.5.3 | 1 | met | `tests/test_household.py`, `tests/test_sessions.py` | Changes use POST forms or unsafe API methods; sign-out by GET shows a confirmation form. |
| V3.5.4 | 2 | partial | [ADR 0055](../adr/0055-serving-under-a-path-prefix.md) | One application per origin by default, but serving under a path prefix can share an origin with another application. |
| V3.5.5 | 2 | met | `src/housecairn/templates/core/service-worker.js` | The service worker ignores messages of another origin and unknown message types. |
| V3.7.1 | 2 | met | `tests/test_security.py` | Only HTML, CSS and vendored JavaScript with a recorded hash are used, no plugins. |
| V3.7.2 | 2 | met | `src/housecairn/core/redirects.py`, `tests/test_redirects.py`, `tests/test_account_screens.py` | Redirect targets must be paths of the site; another host is refused. |

## V4 API and Web Service

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V4.1.1 | 1 | met | `src/housecairn/settings.py`, `src/housecairn/tasks/files.py` | Pages are text/html with UTF-8, the API is JSON and files have a fixed type. |
| V4.1.2 | 2 | partial | `src/housecairn/settings.py` | The HTTPS redirect applies to every path but the health check, API included. |
| V4.1.3 | 2 | met | `src/housecairn/core/proxy.py`, `tests/test_proxy.py` | Forwarding headers are dropped unless they come from a trusted proxy. |
| V4.2.1 | 2 | partial | `src/housecairn/core/gunicorn_logging.py` | Message boundaries are left to Gunicorn and the reverse proxy; nothing in the code checks request smuggling. |
| V4.3.1 | 2 | not applicable |  | The application has no GraphQL API. |
| V4.3.2 | 2 | not applicable |  | The application has no GraphQL API. |
| V4.4.1 | 1 | not applicable | `src/housecairn/asgi.py` | The application uses no WebSocket. |
| V4.4.2 | 2 | not applicable | `src/housecairn/asgi.py` | The application uses no WebSocket. |
| V4.4.3 | 2 | not applicable | `src/housecairn/asgi.py` | The application uses no WebSocket. |
| V4.4.4 | 2 | not applicable | `src/housecairn/asgi.py` | The application uses no WebSocket. |

## V5 File Handling

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V5.1.1 | 2 | met | [ADR 0030](../adr/0030-photo-storage-and-processing.md), [ADR 0034](../adr/0034-task-attachments.md), [ADR 0042](../adr/0042-rate-limits-quotas-language-and-instance-name.md), [ADR 0048](../adr/0048-export-format-and-restore.md) | Accepted types, size limits, unpacked limits and download handling are documented per upload feature. |
| V5.2.1 | 1 | met | `src/housecairn/core/middleware.py`, `tests/test_photos.py`, `tests/test_tasks_files.py` | Files above the configured limit are refused before being read. |
| V5.2.2 | 1 | met | `src/housecairn/tasks/files.py`, `tests/test_photos.py`, `tests/test_tasks_files.py` | The type is decided from the content and the extension is set from that type. |
| V5.2.3 | 2 | met | `src/housecairn/tasks/files.py`, `src/housecairn/homes/restore.py`, `tests/test_restore_security.py`, `tests/test_tasks_files.py` | Entry count and unpacked size are checked before unpacking. |
| V5.3.1 | 1 | met | `tests/test_tasks_files.py` | Uploaded files are outside every public address and served only by views. |
| V5.3.2 | 1 | met | `tests/test_photos.py`, `tests/test_tasks_files.py`, `tests/test_restore_security.py` | Stored names come from identifiers, never from the sender. |
| V5.4.1 | 2 | met | `src/housecairn/tasks/files.py`, `src/housecairn/rooms/files.py` | Content-Disposition names files after their identifier. |
| V5.4.2 | 2 | met | `src/housecairn/tasks/vcard.py`, `src/housecairn/homes/csv_export.py`, `tests/test_tasks_files.py` | Served names are identifiers or slugs, or encoded with Django's RFC 6266 helper. |
| V5.4.3 | 2 | not met |  | Uploaded files are not scanned by an antivirus. |

## V6 Authentication

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V6.1.1 | 1 | met | [ADR 0024](../adr/0024-open-sign-up-and-anti-robot-check.md), [ADR 0025](../adr/0025-rate-limit-counters-and-workers.md), [ADR 0042](../adr/0042-rate-limits-quotas-language-and-instance-name.md) | Rate limits, the sign-up proof of work and the counters are documented. |
| V6.1.2 | 2 | met | `docs/administration/passwords.md`, `src/housecairn/accounts/password_validators.py` | The list is documented: the product name, the instance name, the host of the public address, and the address, display name and homes of the account, with how each word is read. |
| V6.1.3 | 2 | partial | [ADR 0007](../adr/0007-authentication-and-api-tokens.md), [ADR 0018](../adr/0018-sign-in-page-and-passkeys.md), [ADR 0021](../adr/0021-per-home-single-sign-on.md), [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) | Each sign-in pathway is documented in its own ADR, not together with a comparison of strengths. |
| V6.2.1 | 1 | met | `src/housecairn/settings.py` | Passwords need at least 12 characters. |
| V6.2.2 | 1 | met | `src/housecairn/accounts/forms.py` |  |
| V6.2.3 | 1 | met | `src/housecairn/accounts/forms.py` | The change form, based on django-allauth's, asks for the current password. |
| V6.2.4 | 1 | met | `src/housecairn/settings.py` | Django's common password validator checks a list of 20,000 common passwords. |
| V6.2.5 | 1 | partial | `src/housecairn/settings.py` | No composition rule, but Django's numeric validator refuses passwords made only of digits. |
| V6.2.6 | 1 | met | `src/housecairn/accounts/forms.py` |  |
| V6.2.7 | 1 | met | `src/housecairn/accounts/forms.py` | Password fields carry autocomplete hints and nothing blocks pasting. |
| V6.2.8 | 1 | met | `src/housecairn/accounts/forms.py` | Password fields are not stripped or truncated. |
| V6.2.9 | 2 | met | `src/housecairn/settings.py` | No maximum length is set on passwords. |
| V6.2.10 | 2 | met | `src/housecairn/settings.py` | No password expiry or periodic rotation is configured. |
| V6.2.11 | 2 | met | `src/housecairn/accounts/password_validators.py`, `src/housecairn/settings.py` (`AUTH_PASSWORD_VALIDATORS`), `tests/test_password_context_words.py` | `ContextWordValidator` refuses a password that contains a word of that list, ignoring case, accents and simple leetspeak, on every path that sets a password (sign-up, change, reset, invitations, first-account screen, management commands). Passwords set before are not checked again. |
| V6.2.12 | 2 | partial | `src/housecairn/settings.py` | Only Django's common password list is checked, not a breached password corpus. |
| V6.3.1 | 1 | met | `src/housecairn/instance/ratelimits.py`, `tests/test_proxy.py`, `tests/test_admin_login.py`, [ADR 0042](../adr/0042-rate-limits-quotas-language-and-instance-name.md) |  |
| V6.3.2 | 1 | met | `src/housecairn/accounts/setup.py`, `tests/test_setup_screen.py`, [ADR 0056](../adr/0056-first-administrator-on-a-web-screen.md) | No account ships with the application; the first administrator needs a one-time code. |
| V6.3.3 | 2 | partial | `src/housecairn/homes/sso.py`, `src/housecairn/accounts/second_factor.py`, `tests/test_home_second_factor.py`, [ADR 0098](../adr/0098-second-factor-required-per-home.md) | Multi-factor authentication is required per home, on the decision of its owner, and is off by default; there is no instance-wide requirement, and a sign-in through a provider does not count as a factor. Where a home requires it, the web pages, the API and its tokens, the phone connection and the export enforce it, and the calendar feed leaves that home out; recovery codes alone do not count. |
| V6.3.4 | 2 | partial | `tests/test_admin_login.py`, `tests/test_credential_boundary.py`, `tests/test_token_sso.py`, [ADR 0057](../adr/0057-api-tokens-of-a-home-that-requires-a-provider.md) | Controls are enforced across pathways, but the pathways are not inventoried in one document. |
| V6.4.1 | 1 | met | `src/housecairn/accounts/setup.py`, `tests/test_setup_screen.py`, `tests/test_invitations.py` | The setup code and invitation links are random, single-use and expire. |
| V6.4.2 | 1 | met | `src/housecairn/settings.py`, `src/housecairn/accounts/forms.py` | Accounts have no password hint or secret question. |
| V6.4.3 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/accounts/sessions.py`, `tests/test_sessions.py` (`test_resetting_the_password_ends_the_other_sessions`) | Reset does not sign in, so the second factor is still asked, and it ends the other sessions. |
| V6.4.4 | 2 | partial | `src/housecairn/settings.py` | Recovery codes cover a lost factor; no identity proofing process is defined otherwise. |
| V6.5.1 | 2 | met | `src/housecairn/accounts/mfa.py`, `src/housecairn/accounts/second_factor.py`, `tests/test_totp_used_once.py`, `tests/test_setup_screen.py`, [ADR 0098](../adr/0098-second-factor-required-per-home.md) | Recovery codes and the setup code are single-use, recorded in the database. The last accepted time step of the authenticator app is recorded in the database too, and a step at or before it is refused, whatever the web process and the cache. |
| V6.5.2 | 2 | partial | `src/housecairn/accounts/mfa.py`, `src/housecairn/instance/crypto.py`, `tests/test_authenticator_secrets.py`, [ADR 0101](../adr/0101-authenticator-secrets-encrypted-at-rest.md) | The recovery codes are not stored: django-allauth derives them from a 320-bit random seed, which is now encrypted at rest (Fernet, a key of its own) instead of stored in the clear. It is encrypted, not hashed, because it must be read back to derive the codes. The requirement asks for a salted hash of lookup secrets under 112 bits, and the 8-digit codes are under it: whoever has the database and `SECRET_KEY` can derive them. |
| V6.5.3 | 2 | met | `src/housecairn/accounts/setup.py`, `src/housecairn/settings.py` | django-allauth and the setup code use Python's secrets module. |
| V6.5.4 | 2 | met | `src/housecairn/settings.py` | Recovery codes have 8 digits and the setup code is long and random. |
| V6.5.5 | 2 | met | `src/housecairn/settings.py`, `tests/test_setup_screen.py` | TOTP uses a 30 second period and the setup code expires after an hour. |
| V6.6.1 | 2 | not applicable |  | No out-of-band or phone authentication is offered. |
| V6.6.2 | 2 | not applicable |  | No out-of-band or phone authentication is offered. |
| V6.6.3 | 2 | not applicable |  | No out-of-band or phone authentication is offered. |
| V6.8.1 | 2 | met | `src/housecairn/settings.py`, `tests/test_oidc_signup.py`, `tests/test_home_sso.py` | Identities are keyed by provider and subject; a matching address never takes over an account. |
| V6.8.2 | 2 | partial | `src/housecairn/settings.py` | django-allauth checks the ID token signature, except when the token comes directly from the token endpoint over TLS. |
| V6.8.3 | 2 | not applicable |  | The application does not use SAML. |
| V6.8.4 | 2 | partial | `src/housecairn/homes/sso.py`, [ADR 0021](../adr/0021-per-home-single-sign-on.md) | A home can require a given provider, but acr or amr claims are not checked. |

## V7 Session Management

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V7.1.1 | 2 | met | [ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md), `src/housecairn/accounts/session_limits.py` | Idle and absolute limits are documented with their justification. |
| V7.1.2 | 2 | partial | [ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md) | Sessions are listed and can be ended, but the allowed number of concurrent sessions is not stated. |
| V7.1.3 | 2 | partial | [ADR 0021](../adr/0021-per-home-single-sign-on.md), `src/housecairn/instance/reauth.py` | Per-home sign-in providers are documented, but session coordination with them is not. |
| V7.2.1 | 1 | met | `src/housecairn/apitokens/authentication.py`, `src/housecairn/settings.py` | Sessions are stored and checked on the server; API tokens are checked against stored hashes. |
| V7.2.2 | 1 | met | `src/housecairn/settings.py` | Sessions use dynamically generated Django session keys. |
| V7.2.3 | 1 | met | `src/housecairn/settings.py` | Django session keys are 32 random characters from a CSPRNG. |
| V7.2.4 | 1 | met | `src/housecairn/accounts/sessions.py`, `tests/test_sessions.py` (`test_signing_in_issues_a_new_session_key`) | Django issues a new session key at each sign-in. |
| V7.3.1 | 2 | met | `src/housecairn/accounts/sessions.py`, `src/housecairn/accounts/session_limits.py`, `tests/test_sessions.py`, [ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md) |  |
| V7.3.2 | 2 | met | `src/housecairn/accounts/sessions.py`, `tests/test_sessions.py`, [ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md) |  |
| V7.4.1 | 1 | met | `src/housecairn/accounts/sessions.py`, `tests/test_sessions.py` | Sign-out and expiry remove the session on the server. |
| V7.4.2 | 1 | met | `src/housecairn/accounts/services.py`, `src/housecairn/accounts/admin.py`, `tests/test_apitokens.py` | A deleted or switched-off account is no longer resolved from its sessions or tokens. |
| V7.4.3 | 2 | met | `src/housecairn/accounts/sessions.py`, `tests/test_sessions.py` | Changing the password or a second factor ends every other session. |
| V7.4.4 | 2 | met | `src/housecairn/templates/shell/navigation.html`, `src/housecairn/templates/core/more.html` |  |
| V7.4.5 | 2 | partial | `src/housecairn/accounts/admin.py` | An administrator can switch off or delete an account, but has no action to end sessions. |
| V7.5.1 | 2 | partial | `src/housecairn/settings.py`, `src/housecairn/instance/reauth.py` | Second factor changes require re-authentication, but changing the email address does not. |
| V7.5.2 | 2 | partial | `src/housecairn/accounts/sessions.py`, `src/housecairn/accounts/views.py`, `tests/test_sessions.py`, [ADR 0095](../adr/0095-session-lifetime-and-list-of-sessions.md) | Users can view and end their sessions, but ending them does not ask to authenticate again. |
| V7.6.1 | 2 | partial | `src/housecairn/instance/reauth.py`, [ADR 0021](../adr/0021-per-home-single-sign-on.md) | Session lifetime is local; the identity provider's session is not coordinated. |
| V7.6.2 | 2 | met | `src/housecairn/settings.py`, `tests/test_oauth.py` | Sessions start only from an explicit sign-in; OAuth always asks for approval. |

## V8 Authorization

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V8.1.1 | 1 | met | [ADR 0006](../adr/0006-home-scoping.md), [ADR 0020](../adr/0020-household-roles-and-invitations.md), [ADR 0022](../adr/0022-instance-administrator-without-content.md) |  |
| V8.1.2 | 2 | partial | [ADR 0020](../adr/0020-household-roles-and-invitations.md), [ADR 0086](../adr/0086-a-read-only-member-syncs-their-own-reports.md) | Role rules are documented per action, not as field-level read and write rules. |
| V8.2.1 | 1 | met | `src/housecairn/homes/scoping.py`, `src/housecairn/apitokens/permissions.py`, `tests/test_household.py`, `tests/test_apitokens.py` |  |
| V8.2.2 | 1 | met | `src/housecairn/homes/scoping.py`, `tests/test_photos.py`, `tests/test_apitokens.py`, [ADR 0006](../adr/0006-home-scoping.md) | Objects are reached through the home of the member; another home answers 404. |
| V8.2.3 | 2 | partial | `src/housecairn/accounts/admin.py`, `src/housecairn/demo/guards.py` | Serializers and forms list their fields explicitly, but there are no per-role field permissions. |
| V8.3.1 | 1 | met | `src/housecairn/homes/scoping.py`, `src/housecairn/apitokens/permissions.py`, [ADR 0002](../adr/0002-single-service-layer.md) | Authorization is checked on the server in views, permissions and services. |
| V8.4.1 | 2 | met | `src/housecairn/homes/scoping.py`, `tests/test_apitokens.py`, `tests/test_restore_security.py`, [ADR 0006](../adr/0006-home-scoping.md) | Each home is a tenant and cross-home access or references are refused. |

## V9 Self-contained Tokens

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V9.1.1 | 1 | met | `src/housecairn/homes/csv_import.py`, `src/housecairn/settings.py` | Signed values are read with Django signing (HMAC) and ID tokens are verified by django-allauth before use. |
| V9.1.2 | 1 | partial | `src/housecairn/homes/csv_import.py`, `src/housecairn/settings.py` | Django signing uses a fixed HMAC algorithm, but allauth takes the ID token algorithm from its header without an explicit allowlist. |
| V9.1.3 | 1 | met | `src/housecairn/settings.py`, `src/housecairn/instance/providers.py`, [ADR 0041](../adr/0041-sign-in-providers-in-the-interface.md) | Signing keys come from SECRET_KEY or from the jwks_uri of the issuer configured by the administrator. |
| V9.2.1 | 1 | met | `src/housecairn/homes/csv_import.py` | Signed previews carry a max_age and ID tokens are checked for exp. |
| V9.2.2 | 2 | met | `src/housecairn/homes/csv_import.py`, `src/housecairn/apitokens/authentication.py` | Each signed value has its own salt and token prefixes separate access tokens, refresh tokens and API tokens. |
| V9.2.3 | 2 | met | `src/housecairn/settings.py` | ID tokens are accepted only with the client identifier as audience; other tokens are opaque and checked in the database. |
| V9.2.4 | 2 | met | `src/housecairn/notifications/webpush.py`, [ADR 0066](../adr/0066-notifications-on-the-device-by-web-push.md) | The only issued JWT, the VAPID header, names the origin of the push service as its audience. |

## V10 OAuth and OIDC

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V10.1.1 | 2 | met | [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md), `src/housecairn/apitokens/authentication.py` | OAuth tokens go only to the native mobile app; browser pages use the session cookie. |
| V10.1.2 | 2 | met | `src/housecairn/settings.py`, [ADR 0021](../adr/0021-per-home-single-sign-on.md) | As OIDC client, django-allauth binds the flow to the session with state and PKCE. |
| V10.2.1 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/instance/models.py`, `docs/administration/oidc.md` | PKCE is on by default for every provider and allauth always checks state. |
| V10.2.2 | 2 | partial | [ADR 0021](../adr/0021-per-home-single-sign-on.md), [ADR 0041](../adr/0041-sign-in-providers-in-the-interface.md) | Each provider has its own callback address, but the iss parameter of the authorization response is not checked. |
| V10.3.1 | 2 | met | `src/housecairn/apitokens/authentication.py`, `src/housecairn/apitokens/oauth.py` | Access tokens are opaque, issued by this server and looked up in its own database. |
| V10.3.2 | 2 | met | `src/housecairn/apitokens/permissions.py`, `tests/test_oauth.py` | The scope of the token and the homes of its connection limit what it opens. |
| V10.3.3 | 2 | met | `src/housecairn/apitokens/authentication.py` | The user comes from the database record of the token, never from a reassignable claim. |
| V10.3.4 | 2 | met | `src/housecairn/apitokens/connections.py`, [ADR 0057](../adr/0057-api-tokens-of-a-home-that-requires-a-provider.md) | A connection keeps the provider used at sign-in, required by homes that demand single sign-on. |
| V10.4.1 | 1 | met | `src/housecairn/settings.py`, `tests/test_oauth.py` | Only the registered redirect URI is accepted, matched exactly. |
| V10.4.2 | 1 | partial | `tests/test_oauth.py` | A code works once, but tokens already issued from it are not revoked when it is replayed. |
| V10.4.3 | 1 | met | `src/housecairn/settings.py`, [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) | Authorization codes expire after 60 seconds. |
| V10.4.4 | 1 | met | `src/housecairn/settings.py`, `tests/test_oauth.py` | The mobile client has only the authorization code and refresh token grants; implicit and password are refused. |
| V10.4.5 | 1 | met | `src/housecairn/apitokens/oauth.py`, `tests/test_oauth.py` | Refresh tokens rotate at each use and a reused one revokes the whole connection. |
| V10.4.6 | 2 | met | `src/housecairn/settings.py`, `tests/test_oauth.py` | PKCE is required with S256 only; plain and missing challenges are refused. |
| V10.4.7 | 2 | not applicable | [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) | Dynamic client registration is not offered. |
| V10.4.8 | 2 | met | `src/housecairn/apitokens/oauth.py` (`ConnectionValidator`), `src/housecairn/settings.py`, `tests/test_mobile_sign_in_limit.py`, [ADR 0100](../adr/0100-absolute-lifetime-of-the-sign-in-of-a-phone.md) | A phone signs in again `HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS` days after its sign-in (90 by default), however often its refresh token rotated; the 90-day idle limit stays. The access token issued just before the limit opens nothing after it. |
| V10.4.9 | 2 | met | `src/housecairn/apitokens/connections.py`, `tests/test_connected_apps.py` | A person revokes each connected phone from the web interface. |
| V10.4.10 | 2 | not applicable | [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) | The only OAuth client is public; there is no confidential client. |
| V10.4.11 | 2 | met | `src/housecairn/settings.py`, `src/housecairn/apitokens/oauth_views.py`, `tests/test_oauth.py` | The client has the scopes sync and homes.create only, the latter only when ticked at consent. |
| V10.5.1 | 2 | partial | `src/housecairn/settings.py` | State and PKCE bind the flow, but django-allauth sends and checks no nonce. |
| V10.5.2 | 2 | met | `src/housecairn/accounts/adapters.py`, [ADR 0007](../adr/0007-authentication-and-api-tokens.md) | Identities are keyed by provider and sub; an email claim never links an existing account. |
| V10.5.3 | 2 | partial | `src/housecairn/instance/providers.py` | The ID token issuer is checked against the metadata, but the metadata issuer is not compared with the configured address. |
| V10.5.4 | 2 | met | `src/housecairn/settings.py` | django-allauth checks that the aud claim equals the client identifier. |
| V10.5.5 | 2 | not applicable | `src/housecairn/settings.py` | OIDC back-channel logout is not supported. |
| V10.6.1 | 2 | not applicable | `src/housecairn/settings.py`, [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) | The application is not an OpenID Provider; OIDC_ENABLED is off. |
| V10.6.2 | 2 | not applicable | `src/housecairn/settings.py`, [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) | The application is not an OpenID Provider and offers no RP-initiated logout. |
| V10.7.1 | 2 | met | `src/housecairn/settings.py`, `tests/test_oauth.py` | The consent page is always shown, even when the client asks to skip it. |
| V10.7.2 | 2 | met | `src/housecairn/apitokens/oauth_views.py`, `tests/test_oauth.py` | The consent page shows the server, the homes, the right to create homes and the phone name as a label. |
| V10.7.3 | 2 | met | `tests/test_connected_apps.py`, `src/housecairn/apitokens/connections.py` | Connected phones are listed, their homes changed and each revoked. |

## V11 Cryptography

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V11.1.1 | 2 | partial | [cryptography](cryptography.md), `src/housecairn/instance/crypto.py`, `tests/test_authenticator_secrets.py`, [ADR 0060](../adr/0060-secret-key-apart-from-the-backups.md), [ADR 0101](../adr/0101-authenticator-secrets-encrypted-at-rest.md) | Rotation through SECRET_KEY_FALLBACKS is documented, and each use of the encryption at rest has its own key (an HKDF context and a prefix per use: instance settings, authenticator secrets). But every key still derives from the one SECRET_KEY, which also signs and serves sessions, and no key lifecycle (generation, schedule, retirement) follows a key management standard. |
| V11.1.2 | 2 | met | [cryptography](cryptography.md) | The inventory of algorithms and keys, where each is used, and their rotation is documented. |
| V11.2.1 | 2 | met | `src/housecairn/instance/crypto.py`, `src/housecairn/notifications/webpush.py`, `uv.lock` | Cryptography uses the cryptography package, Django and Python's secrets module, with no own primitive. |
| V11.2.2 | 2 | partial | `src/housecairn/instance/crypto.py`, `src/housecairn/settings.py` | Stored secrets carry a version prefix and MultiFernet allows key rotation, but the cipher itself is fixed. |
| V11.2.3 | 2 | met | `src/housecairn/instance/crypto.py`, `src/housecairn/notifications/webpush.py`, `src/housecairn/apitokens/services.py` | AES-128, HMAC-SHA256, P-256 and 256-bit random secrets give at least 128 bits of security. |
| V11.3.1 | 1 | met | `src/housecairn/instance/crypto.py`, `src/housecairn/notifications/webpush.py` | No ECB mode nor RSA PKCS#1 v1.5 encryption is used by the application. |
| V11.3.2 | 1 | partial | `src/housecairn/instance/crypto.py`, `src/housecairn/notifications/webpush.py` | Web Push uses AES-GCM, but secrets at rest use Fernet, which is AES-128-CBC with HMAC-SHA256. |
| V11.3.3 | 2 | met | `src/housecairn/instance/crypto.py`, `src/housecairn/notifications/webpush.py` | Fernet authenticates with HMAC-SHA256 and Web Push uses AES-GCM. |
| V11.4.1 | 1 | met | `src/housecairn/apitokens/services.py`, `src/housecairn/homes/exports.py` | SHA-256 is used everywhere; no MD5 or SHA-1 appears in the application code. |
| V11.4.2 | 2 | met | `src/housecairn/settings.py` | Passwords use Django's default PBKDF2-SHA256 hasher with its current iteration count. |
| V11.4.3 | 2 | met | `src/housecairn/homes/exports.py`, `src/housecairn/homes/restore.py` | Integrity checks of archives and files use SHA-256. |
| V11.4.4 | 2 | not applicable | `src/housecairn/instance/crypto.py` | No key is derived from a password; the encryption key comes from SECRET_KEY through HKDF. |
| V11.5.1 | 2 | met | `src/housecairn/apitokens/services.py`, `src/housecairn/calendar/feeds.py`, `src/housecairn/labels/models.py`, `src/housecairn/entrypoint.py` | Secrets come from Python's secrets module with 128 bits or more. |
| V11.6.1 | 2 | met | `src/housecairn/notifications/webpush.py` | VAPID keys are P-256 keys from the cryptography package, signing with ES256. |

## V12 Secure Communication

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V12.1.1 | 1 | partial | `docs/administration/reverse-proxy.md`, `src/housecairn/core/netguard.py`, [ADR 0012](../adr/0012-configuration-and-security-defaults.md) | TLS is terminated by the reverse proxy, whose versions the application does not control; outgoing calls require TLS 1.2 or later. |
| V12.1.2 | 2 | partial | `docs/administration/reverse-proxy.md`, [ADR 0012](../adr/0012-configuration-and-security-defaults.md) | Cipher suites are those of the reverse proxy; the documentation does not set them. |
| V12.1.3 | 2 | not applicable |  | mTLS client certificates are not used. |
| V12.2.1 | 1 | met | `src/housecairn/settings.py`, `tests/test_security.py`, [ADR 0012](../adr/0012-configuration-and-security-defaults.md) | HTTPS redirect, HSTS and secure cookies are on by default; plain HTTP is only for the mobile app on a local address. |
| V12.2.2 | 1 | partial | `docs/administration/reverse-proxy.md` | The proxy examples obtain Let's Encrypt certificates, but the certificate is the operator's choice. |
| V12.3.1 | 2 | partial | `docs/administration/email.md`, `compose.yaml` | SMTP uses TLS by default, but the proxy to application link and PostgreSQL are not encrypted by default. |
| V12.3.2 | 2 | met | `src/housecairn/core/netguard.py`, `src/housecairn/instance/providers.py`, `tests/test_netguard.py` | Outgoing TLS uses Python's default context, which validates certificates and host names. |
| V12.3.3 | 2 | partial | `docs/administration/reverse-proxy.md`, `src/housecairn/apitokens/transport.py` | The reverse proxy reaches the application over plain HTTP, expected on a local or loopback link. |
| V12.3.4 | 2 | partial | `docs/administration/reverse-proxy.md` | No internal TLS between components is set up, so no internal certificate trust is configured. |

## V13 Configuration

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V13.1.1 | 2 | partial | `docs/administration/hardening.md`, [index](index.md), [ADR 0059](../adr/0059-notifications-refuse-private-networks.md) | Outgoing connections are described feature by feature, but no single document lists every communication need. |
| V13.2.1 | 2 | partial | `src/housecairn/settings.py`, `compose.yaml` | The database and mail server use static passwords from the environment, not short-lived credentials. |
| V13.2.2 | 2 | partial | `Dockerfile`, `docs/administration/hardening.md` | The container runs unprivileged with no capability, but database account privileges are not documented. |
| V13.2.3 | 2 | met | `compose.yaml`, `deploy/postgres.env.example`, `src/housecairn/entrypoint.py`, [ADR 0056](../adr/0056-first-administrator-on-a-web-screen.md) | No default credential ships: the database password must be generated and the secret key is random. |
| V13.2.4 | 2 | partial | `src/housecairn/core/netguard.py`, `src/housecairn/notifications/devices.py`, [ADR 0059](../adr/0059-notifications-refuse-private-networks.md) | Web Push is limited to four push services, but other outgoing calls use a denylist of private addresses, not an allowlist. |
| V13.2.5 | 2 | partial | `src/housecairn/core/netguard.py`, [ADR 0059](../adr/0059-notifications-refuse-private-networks.md) | The server refuses private and metadata addresses but has no allowlist of hosts it may call. |
| V13.3.1 | 2 | partial | `src/housecairn/entrypoint.py`, `src/housecairn/instance/crypto.py`, [ADR 0060](../adr/0060-secret-key-apart-from-the-backups.md) | Secrets live in environment variables, a key file and encrypted database fields, not in a key vault. |
| V13.3.2 | 2 | met | `src/housecairn/entrypoint.py`, [ADR 0060](../adr/0060-secret-key-apart-from-the-backups.md), `Dockerfile` | The key file is mode 600 for the application user and kept out of backups. |
| V13.4.1 | 1 | met | `.dockerignore`, `Dockerfile` | The image build context excludes .git and everything not copied explicitly. |
| V13.4.2 | 2 | met | `src/housecairn/settings.py`, `tests/test_security.py` | DEBUG is off by default and a test checks it. |
| V13.4.3 | 2 | met | `src/housecairn/settings.py`, [ADR 0015](../adr/0015-container-image-and-publication.md) | Static files are served by WhiteNoise, which lists no directory; uploaded files go through authorized views. |
| V13.4.4 | 2 | partial | `src/housecairn/urls.py` | No view echoes a TRACE request, but TRACE is not refused explicitly for function views. |
| V13.4.5 | 2 | met | `tests/test_api_schema.py`, `src/housecairn/core/views.py`, `docs/administration/hardening.md` | The API schema and docs need authentication and /healthz says only ok. |

## V14 Data Protection

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V14.1.1 | 2 | met | [data](data.md) | Sensitive data is classified into protection levels. |
| V14.1.2 | 2 | partial | [data](data.md) | Protection levels are documented, but not a full set of requirements for each level. |
| V14.2.1 | 1 | partial | `src/housecairn/settings.py`, `src/housecairn/core/log_redaction.py`, `src/housecairn/calendar/feeds.py`, `tests/test_secret_urls_in_logs.py` | Access tokens in query strings are refused, but calendar feed and invitation links carry their secret in the URL by design. The logs of the application mask them on every handler; the reverse proxy's logs, and logs written before the masking, may still hold them. |
| V14.2.2 | 2 | partial | `src/housecairn/core/offline.py`, `src/housecairn/calendar/views.py` | Sensitive answers such as feeds and tokens are no-store, but ordinary pages are not marked against shared caches. |
| V14.2.3 | 2 | met | `tests/test_security.py`, [ADR 0011](../adr/0011-no-external-resources-and-csp.md), [index](index.md) | No telemetry and no third-party resource; a test refuses external URLs in templates and static files. |
| V14.2.4 | 2 | partial | `src/housecairn/instance/crypto.py`, `src/housecairn/core/log_redaction.py`, [ADR 0023](../adr/0023-audit-log-export-erasure-and-email-alerts.md) | Encryption of secrets, log redaction and export erasure exist, but not tied to a documented set of requirements per level. |
| V14.3.1 | 1 | met | `src/housecairn/core/offline.py`, `tests/test_pwa.py`, [ADR 0065](../adr/0065-installable-application-and-offline-reading.md) | Pages kept offline are purged by the service worker on sign-out, 401 and 403. |
| V14.3.2 | 2 | partial | `src/housecairn/core/middleware.py`, `src/housecairn/core/offline.py` | Creation forms and secret pages send no-store, but most authenticated pages only send private. |
| V14.3.3 | 2 | partial | `src/housecairn/static/js/webpush.js`, `src/housecairn/core/offline.py`, [ADR 0065](../adr/0065-installable-application-and-offline-reading.md) | localStorage holds only the state of the push offer, but the service worker cache keeps Today and task pages. |

## V15 Secure Coding and Architecture

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V15.1.1 | 1 | partial | `SECURITY.md`, [ADR 0014](../adr/0014-continuous-integration-and-supply-chain.md), [ADR 0015](../adr/0015-container-image-and-publication.md), `.github/dependabot.yml` | Updates are weekly and fixable high vulnerabilities block the build, but no remediation time frames are documented. |
| V15.1.2 | 2 | met | `uv.lock`, `.github/workflows/image.yml`, `.github/workflows/dependency-review.yml`, [ADR 0015](../adr/0015-container-image-and-publication.md) | Dependencies are locked with hashes and each published image has an attested SBOM. |
| V15.1.3 | 2 | partial | `docs/administration/rate-limits.md`, [ADR 0070](../adr/0070-slow-network-calls-in-the-background.md), [ADR 0042](../adr/0042-rate-limits-quotas-language-and-instance-name.md) | Rate limits, quotas and background network calls are documented, but no single list of resource-heavy functions exists. |
| V15.2.1 | 1 | partial | `.github/workflows/image-scan.yml`, [ADR 0015](../adr/0015-container-image-and-publication.md) | A daily scan fails on fixable high or critical flaws, but without documented time frames compliance cannot be judged. |
| V15.2.2 | 2 | met | `src/housecairn/core/netguard.py`, `src/housecairn/instance/ratelimits.py`, `docs/administration/rate-limits.md`, [ADR 0070](../adr/0070-slow-network-calls-in-the-background.md) | Rate limits, file quotas, size and time limits on fetches and background jobs protect availability. |
| V15.2.3 | 2 | met | `Dockerfile`, `.dockerignore` | The image leaves out tests, manage.py, Redoc and the browsable API assets. |
| V15.3.1 | 1 | met | `src/housecairn/api_urls.py`, [ADR 0004](../adr/0004-versioned-rest-api.md) | API serializers list their fields explicitly; none uses __all__. |
| V15.3.2 | 2 | partial | `src/housecairn/core/netguard.py`, `src/housecairn/notifications/outbound.py`, `tests/test_netguard.py` | Notifications follow no redirect and link previews check each hop, but allauth's OIDC requests follow redirects. |
| V15.3.3 | 2 | met | `src/housecairn/api_urls.py`, [ADR 0002](../adr/0002-single-service-layer.md) | Serializers and forms declare their writable fields explicitly, with read-only fields marked. |
| V15.3.4 | 2 | met | `src/housecairn/core/proxy.py`, `tests/test_proxy.py`, `docs/administration/reverse-proxy.md` | Forwarding headers count only from trusted proxies and the client address is resolved once. |
| V15.3.5 | 2 | met | `pyproject.toml`, `src/housecairn/accounts/setup.py` | Python with strict mypy, typed serializers and constant-time comparisons; no loose comparison exists. |
| V15.3.6 | 2 | partial | `src/housecairn/static/js` | The JavaScript does not merge untrusted objects, but no rule or test guards against prototype pollution. |
| V15.3.7 | 2 | met | `src/housecairn/settings.py` | Django keeps query string and body apart, and the API parses JSON bodies only. |

## V16 Security Logging and Error Handling

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V16.1.1 | 2 | partial | [logs](logging.md), `tests/test_audit_log_inventory.py`, `src/housecairn/settings.py` | The inventory covers the two processes of the container (gunicorn, task worker), the entry point and the audit log: events, formats, storage, access, retention, and every audit action, checked against the code by a test. The logs of the reverse proxy and of the database server are the operator's and are not inventoried; the process log has no retention of its own. |
| V16.2.1 | 2 | partial | `src/housecairn/audit/models.py`, `src/housecairn/settings.py` | Audit entries record when, who, what and the home, but process log lines have no formatter adding time or source. |
| V16.2.2 | 2 | partial | `src/housecairn/settings.py`, `src/housecairn/audit/models.py` | Audit times are stored as UTC, but process log lines rely on the container runtime for timestamps. |
| V16.2.3 | 2 | partial | `src/housecairn/settings.py`, [logs](logging.md), `tests/test_secret_urls_in_logs.py` | Logs go only to the standard streams and the audit table, as the inventory says, and a test checks that every handler masks secret addresses. No test compares the handlers with the inventory. |
| V16.2.4 | 2 | partial | `src/housecairn/settings.py`, `src/housecairn/core/gunicorn_logging.py` | Logs use the standard Python and gunicorn formats, not a structured common format. |
| V16.2.5 | 2 | partial | `src/housecairn/core/log_redaction.py`, `tests/test_log_redaction.py`, `tests/test_secret_urls_in_logs.py`, `src/housecairn/notifications/outbound.py`, [logs](logging.md) | Secrets carried in addresses (calendar feed, invitations, email confirmation, password reset, the code and state of a provider callback) are masked on every handler of the process, notification addresses are kept out, and no logging call is given a password, a code or a token. Limits: the masking covers the declared routes and query names, a secret in the query string of a future route is not detected, the first-account code is written to the log on purpose, and logs written before the masking may still hold links that work. |
| V16.3.1 | 2 | partial | `src/housecairn/audit/signals.py`, `src/housecairn/accounts/creation.py`, `tests/test_audit_account.py`, `tests/test_account_created.py`, [ADR 0097](../adr/0097-account-scope-of-the-audit-log.md) | Sign-ins by password, passkey or provider, sign-outs, wrong passwords and wrong second-factor codes (counted by the hour), changes of the second factors, passkeys and password, and the creation of every account, whatever the way (`account.created`), are logged, with the method and the type of factor; nothing typed is kept. Not logged: attempts refused by the rate limit, and no test covers a refused passkey assertion. |
| V16.3.2 | 2 | partial | `src/housecairn/settings.py` | Django logs 403 answers as warnings, but failed authorization is not recorded as a security event. |
| V16.3.3 | 2 | partial | `src/housecairn/audit/models.py`, [ADR 0023](../adr/0023-audit-log-export-erasure-and-email-alerts.md), [ADR 0045](../adr/0045-generic-lists-with-other-tabs-and-audit-of-content.md) | Sensitive operations are audited, but attempts to bypass input validation or anti-automation are not logged. |
| V16.3.4 | 2 | partial | `src/housecairn/instance/mail.py`, `src/housecairn/core/netguard.py` | Unexpected errors are logged by Django, but backend TLS failures are not always logged. |
| V16.4.1 | 2 | partial | `tests/test_control_characters.py`, `src/housecairn/core/text.py` | Control characters are removed from names in the audit log, but process log messages are not encoded. |
| V16.4.2 | 2 | partial | `src/housecairn/audit/services.py`, `docs/administration/instance.md` | The audit log is read only through role checks, but nothing prevents changes in the database or console logs. |
| V16.4.3 | 2 | partial | `src/housecairn/settings.py` | Logs go to standard output for the operator to collect; the application sends them to no separate system. |
| V16.5.1 | 2 | met | `src/housecairn/templates/500.html`, `src/housecairn/homes/scoping.py`, `tests/test_security.py`, `tests/test_interface.py`, `tests/test_signup.py`, `tests/test_mail_failure.py` | DEBUG is off by default; the error page stands alone and shows no internals; a mail that cannot be sent gives a message, not an error page. |
| V16.5.2 | 2 | met | `src/housecairn/core/netguard.py`, [ADR 0070](../adr/0070-slow-network-calls-in-the-background.md), `tests/test_notifications_in_background.py` | External calls have deadlines and run in the background, and a failure leaves the page working. |
| V16.5.3 | 2 | partial | `src/housecairn/apitokens/oauth.py`, `tests/test_restore_security.py` | Token issuance and restores roll back on error, but fail-closed handling was not verified on every path. |

## V17 WebRTC

| Requirement | Level | Status | Evidence | Remark |
| --- | --- | --- | --- | --- |
| V17.1.1 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |
| V17.2.1 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |
| V17.2.2 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |
| V17.2.3 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |
| V17.2.4 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |
| V17.3.1 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |
| V17.3.2 | 2 | not applicable |  | The application has no WebRTC, TURN, media or signaling server. |

# 0099. The cookies take the `__Host-` prefix when served at the root over HTTPS

- Status: accepted
- Date: 2026-11-29
- Completes: [0012](0012-configuration-and-security-defaults.md) (its secure cookies) and
  [0055](0055-serving-under-a-path-prefix.md) (the path of the cookies under a prefix)

## Context

ASVS 5.0 V3.3.3 (level 2) asks that cookies use the `__Host-` prefix, unless they are designed
to be shared with other hosts. HouseCairn's cookies kept Django's default names: `sessionid`,
`csrftoken`, `django_language`, `messages`, and its own `housecairn_device` (the known device
of the sign-in alerts, ADR 0023). None is meant for another host.

A browser keeps a cookie whose name starts with `__Host-` only when it is `Secure`, has
`Path=/` and no `Domain`, and is set from a secure origin (RFC 6265bis, section 4.1.3.2).
Such a cookie cannot be set nor overwritten by another host of the domain or by a page served
over plain HTTP, which a plain name allows (cookie tossing, session fixation from a sibling
host).

HouseCairn never sets a `Domain`. Its cookies are `Secure` unless `DEBUG` is on or
`SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` are set to `false` (ADR 0012). Under a path
prefix, every cookie is limited to that prefix: `HOUSECAIRN_URL_PREFIX` gives it to the
`*_COOKIE_PATH` settings, and `core.prefix.UrlPrefixMiddleware` puts the prefix of a header
(`HOUSECAIRN_URL_PREFIX_HEADER`, Home Assistant's Ingress) on every cookie of the response
(ADR 0055).

## Decision

**A cookie takes the `__Host-` prefix when it is `Secure` and the application is served at the
root**: `HOUSECAIRN_URL_PREFIX` and `HOUSECAIRN_URL_PREFIX_HEADER` both empty. Otherwise it
keeps its plain name. The decision on the prefix is the maintainer's; the header is a prefix
too, since it changes the path of every cookie.

- **The rule** is `core.cookies.name`, called by `settings.py` at start-up. The names are fixed
  for the life of the process, so that a request with the prefix header and one without it
  read the same cookie.
- **Each cookie follows its own `Secure` flag**: the session cookie `SESSION_COOKIE_SECURE`,
  the CSRF cookie `CSRF_COOKIE_SECURE`. The language, known device and messages cookies follow
  the session's: the language cookie is now `Secure` when the session cookie is
  (`LANGUAGE_COOKIE_SECURE`), the other two already were.
- **The cookies**, at the root over HTTPS: `__Host-sessionid`, `__Host-csrftoken`,
  `__Host-django_language`, `__Host-housecairn_device` and `__Host-messages` (Django's message
  storage, through `core.messages_storage`, which only renames its cookie). The settings are
  `SESSION_COOKIE_NAME`, `CSRF_COOKIE_NAME`, `LANGUAGE_COOKIE_NAME`,
  `HOUSECAIRN_DEVICE_COOKIE_NAME` and `HOUSECAIRN_MESSAGES_COOKIE_NAME`.
- **Over plain HTTP** (`DEBUG`, or `Secure` turned off), the names stay plain: a browser would
  drop a `__Host-` cookie without `Secure`, and nobody could sign in.
- **Nothing reads a cookie name in the browser.** The CSRF cookie is `HttpOnly`; HTMX and the
  scripts take the token from the page (`hx-headers` of `base.html`), never from the cookie.
  The service worker sends no cookie for the pages it keeps (ADR 0065).

## Consequences

- At the update, every browser signed in before is signed out once: its session cookie has
  another name. A form opened before the update is refused once (its CSRF cookie has another
  name); the page loaded again works. The language chosen on the sign-in page is forgotten
  once, and a signed-in person's own language is unchanged (ADR 0074).
- **The known device is not forgotten.** A browser that brings the cookie of before is still
  recognised at its next sign-in, receives the same secret under the new name, and the old
  cookie is removed: the update sends no false "new sign-in" alert. This reading of the old
  name stays as long as browsers may hold it (400 days).
- The old cookies are not deleted otherwise: the server ignores them, and they expire.
- An instance under a prefix, through Home Assistant's Ingress included, sees no change.
- The mobile app signs in with OAuth 2 and calls the API with its access token (ADR 0078): it
  holds no cookie. Its sign-in page, in the browser, signs in again once, like any page.
- Sign-in with a provider (OpenID Connect) and passkeys keep their state in the session: they
  work under the new name, `SameSite=Lax` as before.

## Alternatives considered

- **`__Secure-` under a prefix**: it needs `Secure` only and would allow the prefix path. Not
  taken: the maintainer's decision keeps the plain name under a prefix, and `__Secure-` does not
  stop another host of the domain from setting the cookie, which is what V3.3.3 is about.
- **Always `__Host-`**: a browser drops it under a prefix (`Path` is not `/`) and over plain
  HTTP, and nobody could sign in there.
- **Reading the session under both names during a transition**: it would keep a cookie without
  the protection of the prefix accepted for weeks. A single sign-in again is the price, said in
  the release notes.

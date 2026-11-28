# 0095. Sessions end after a week unused and a month in any case, and each person lists theirs

- Status: accepted for the maintainer, who reviews it with the pull request of this record.
- Date: 2026-11-28
- Related: [0007](0007-authentication-and-api-tokens.md) (sign-in and API tokens),
  [0012](0012-configuration-and-security-defaults.md) (secure defaults),
  [0018](0018-sign-in-page-and-passkeys.md) (sign-in page),
  [0071](0071-demonstration-instance.md) (public accounts),
  [0078](0078-oauth-2-with-pkce-for-the-mobile-app.md) (the phones of the mobile app)

## Context

A browser session had Django's fixed lifetime of 14 days, set again each time the session was
written: no idle limit, no absolute limit, and nothing told a person where they were signed in.
OWASP ASVS 5.0 at level 2, the checklist of version 1.0, asks for an inactivity timeout and an
absolute maximum lifetime, both documented with their reason (V7.1.1, V7.3.1, V7.3.2), and for a
way to see and end one's active sessions (V7.5.2). The sign-in page keeps allauth's **Remember
me**: unticked, the cookie ends with the browser.

HouseCairn is used on a phone, a few times a week, by every member of a household; the
interface is not where its most sensitive secret lives (that is the account itself, protected
by passkeys and a second factor). A limit of minutes, as for a bank, would make people sign in
at almost every use and stop using it.

## Decision

- **Two limits, two variables of the environment.** A session ends after
  `HOUSECAIRN_SESSION_IDLE_DAYS` days without a request (default **7**) and, whatever its use,
  `HOUSECAIRN_SESSION_MAX_DAYS` days after its sign-in (default **30**). Each is a whole number
  of days from 1 to 365; an empty or invalid value keeps its default and writes a warning to the
  log, so that a typing mistake never stops the instance nor makes a session endless. The idle
  limit is never above the absolute one. A week covers someone who uses the application on
  weekends; a month makes every browser prove the password, the passkey or the provider again
  at least monthly.
- **The idle limit is Django's own expiry.** `SESSION_COOKIE_AGE` is the idle limit. A
  middleware, right after authentication, refreshes the session at most once an hour, which
  pushes the expiry of the stored session and of the cookie back: one write an hour, not one a
  request. The limit is exact to that hour.
- **The absolute limit is the time of the sign-in**, written in the session by a receiver of
  Django's `user_logged_in`, so every way of signing in counts (password, passkey, provider, the
  first-account screen). The middleware signs out a session past it.
- **Remember me keeps its meaning.** Ticked, the cookie outlives the browser, within both
  limits; unticked, it ends with the browser, and also within both limits.
- **The list is django-allauth's `usersessions`**, at its address, `/accounts/sessions/`,
  reached from Security and sign-in. It shows the browser and system named by the user agent,
  the sign-in and the last activity, and offers to end one session or all the others; the
  current one is marked and ends with Sign out. A person only ever sees and ends their own
  sessions. allauth's tracking of every request stays off: the middleware writes the last
  activity at its hourly refresh.
- **No client address is kept.** HouseCairn did not keep the address of a sign-in before; the
  list does not start. allauth's model requires one: every row holds the unspecified address
  `0.0.0.0`, set before each save.
- **Changing or resetting the password, and adding, removing or renewing a second factor
  (passkey, authenticator app, recovery codes), end every other session** of the person.
  Django already invalidated the other sessions on a password change; ending them also removes
  them from the list.
- **The update signs everyone out once.** A session opened before has no sign-in time and no
  row in the list: it could not be ended from there. It is signed out at its next request.
- **On a demonstration instance**, the public accounts are shared by every visitor: the list
  shows a visitor their own session only, and ending the others is refused.
- **API tokens and the connections of the mobile app are not sessions.** Nothing here changes
  them: a token ends at its expiry or when it is revoked, a connection when it is revoked, after
  90 days without use, or when the account is deleted or switched off.

## Consequences

- One row a session in allauth's table, and one write an hour for each session in use.
- Every person signs in again once after the update; the phones of the mobile app stay
  connected.
- Rejected: a script that signs out a browser after minutes without a key pressed (it fails
  without JavaScript and does not change the server's limit), and a dedicated package for the
  idle limit, when Django's expiry does it with one setting.

# 0097. Account scope of the audit log

- Status: accepted
- Date: 2026-11-28

## Context

ASVS 5.0 V16.3.1 (level 2) asks that authentication operations be logged: sign-ins that
succeed and fail, and the changes to how an account signs in. The specification asks for
an audit log of "sign-ins, roles, tokens, connectors, exports". The log of ADR 0023 had
two scopes, a home (read by its owners) and the instance (read by the administrators),
and nothing about sign-ins, second factors, passkeys or passwords.

These events concern one account, not a home. Putting them in the log of the instance
would show the administrator when each person signs in, which ADR 0022 keeps from them:
the administrator runs the instance, they do not watch its people. No home log fits.
The database constraint of ADR 0023 accepts a row only as a home entry with its home or
an instance entry without one.

## Decision

**A third scope, `account`**, without a home, whose `target_user` is the account. Its
entries are read by that account only, on **Account activity** (`/me/activity/`, from
Security and sign-in). Neither the instance log nor a home log shows them. They go with
the account when it is erased (a `pre_delete` receiver), where home and instance entries
only lose the reference: the log of an account is about nobody else.

**The smallest migration.** `audit.0002` widens the constraint with one more case,
`scope = "account"` without a home, and adds the choice. No column is added, no row is
rewritten, and every existing row satisfies the new constraint. A model with an
`account` foreign key, or a flag on instance entries, was set aside: the first adds a
column for what `target_user` already says, the second would hide entries from the
instance log by a filter that every reader would have to repeat. Going back deletes the
account entries first, since the former constraint refuses them.

**Where the entries come from.** The signals of Django and of django-allauth, in
`audit/signals.py`, so that every way in is seen by one code: the sign-in page, a
passkey, a provider, the setup and invitation screens, the administration site.

- A sign-in (`user_logged_in`) says how, from the steps allauth notes in the session:
  `signin.password`, `signin.passkey`, `signin.sso` with the provider identifier, or
  `signin.other` (a new account signed in by its own screen); a second factor after the
  password or the provider is its type (`kind`: `totp`, `recovery_codes`, `webauthn`).
  A reauthentication is not a sign-in.
- A sign-out (`user_logged_out`): `signout`.
- A wrong password (`user_login_failed`): `signin.failed`, on the account the typed
  address belongs to, without an actor. A wrong code of the second factor
  (`authentication_failed` of allauth.mfa): `signin.code_failed`, with its type. Both
  are counted by the hour (below).
- The authenticator app, recovery codes and passkeys added, removed or regenerated
  (`authenticator_added`, `authenticator_removed`, `authenticator_reset`), and the
  password changed, set or reset (`password_changed`, `password_set`,
  `password_reset`).

**Nothing that was typed is kept**: no password, no code, no address, no identifier of
the provider account (`uid`). The detail of an entry stays within the closed list of
ADR 0023 (`provider`, `kind`, `count`). The log keeps no network address and no browser
for any action, before or now: these entries follow that rule. The email of a new sign-in
(ADR 0023) gives them to the person, and only to them.

**A wrong password for an address without an account** is not tied to anything and does
not tell which addresses exist. It goes to the instance log as one entry per hour,
`signin.failed_unknown`, whose `count` grows with each failure (its identifier is derived
from the hour, so that two processes add to the same row). The address is never stored.

**A refused sign-in of an account is counted by the hour.** Whoever knows an address can
make its sign-ins fail; one row per failure would let them write about 1,440 rows a day
in the log of that account within the rate limit, and push the person's own sign-ins
out of sight. So an account has one `signin.failed` entry per hour, and one
`signin.code_failed` entry per hour and type of second factor, whose `count` grows with
each failure. Their identifier is derived from the action, the account, the type and the
hour, as for the unknown addresses; the entry keeps the time of the first failure of
the hour. Account activity shows the number ("12 failed sign-ins: wrong password").

**The rate limit bounds the counts.** allauth refuses an attempt beyond its
`login_failed` limit (ADR 0025) before it checks the password: no signal is sent,
nothing is counted. A count is therefore the number of passwords checked within that
limit, and the addresses without an account add to a count, not to rows.

## Consequences

- A person sees their own sign-ins and the changes to how they sign in, and can tell a
  sign-in they did not make; the administrator still sees no one's.
- Every sign-in adds a row. The log still has no purge (ADR 0023); the account rows go
  with the account.
- The entries have no API endpoint yet: the log is read on its screen, which is exempted
  from web/API parity (ADR 0003) as the security screens of allauth it sits with are. An
  endpoint can use `audit.services.account_log` without changing the model.
- The number of refused sign-ins, of an account or of the unknown addresses, is per
  hour, not per attempt: the time of each attempt is not kept. PostgreSQL locks the row of the hour while it adds one; SQLite,
  which has no row lock, may count two failures of the same instant as one.

# 0098. A second factor required per home, and one use per authenticator code

- Status: accepted
- Date: 2026-11-29

## Context

ASVS 5.0 V6.3.3 (level 2) asks that an application be able to require multi-factor
authentication. HouseCairn offers second factors (an authenticator app, passkeys and
security keys, recovery codes, from django-allauth, ADR 0007 and 0018) but required them of
nobody but the administrators of the administration site (ADR 0022).

ASVS 5.0 V6.5.1 (level 2) asks that a one-time code be usable once. django-allauth marks a
used authenticator code in the cache (`TOTP._mark_code_used`, `cache.add`). The default
cache of HouseCairn is the memory of each process (`HOUSECAIRN_CACHE_URL`, `locmemcache://`),
and the image runs two web processes: a code used on one was accepted again on the other for
the rest of its 30 seconds.

## Decision

**A home requires a second factor, on the model of the provider it may require (ADR 0021).**
The decision is the maintainer's: an owner imposes it on the members of their home; there
is no setting of the instance. `Home.requires_second_factor`, false by default, is set on
the **Household** tab by an owner only, next to the sign-in rule, with an entry in the
audit log of the home when it is set (`second_factor.required`) and lifted
(`second_factor.lifted`). A home already set records nothing.

- **What counts.** An authenticator app (TOTP) or a WebAuthn key, a passkey or a security
  key, on the account now. Recovery codes alone do not: they stand in for a factor that is
  lost. The check reads the account, not how the session signed in: django-allauth asks the
  second factor at every sign-in of an account that has one, and passkeys sign in alone.
- **The same checks as the provider.** `homes.sso.signed_in_providers` returns a `SignIn`,
  the providers of the request and whether its account has a second factor; `is_open`,
  `check_open` and `open_homes` read both. So everything that refuses a home locked behind
  a provider refuses this one: the web pages of a home (`HomeScopedMixin`), the API and its
  tokens, the connections of the mobile app and the sync API, the QR labels, the export,
  and the calendar feed, which carries no home that requires one (a plain set of providers
  has no second factor: the feed address proves none). `SecondFactorRequiredError` is a
  kind of `SsoRequiredError`, so that a handler that knows only the second still refuses.
- **What the member sees.** A page of the home opened by its address sends them to
  **Account security** (`mfa_index`) with the reason, in their language. An action, or a
  fragment that HTMX asks for, gets `403` with the same reason and the link. The API answers
  `403` with `"code": "second_factor_required"`; `GET /api/v1/homes/` keeps listing the home
  with `locked: true` and a new field, `requires_second_factor`, which an owner signed in
  sets by `PATCH`, as `required_provider`; an API token cannot. The other homes
  of the member and their account stay open, and leaving the home stays possible.
- **Tokens.** A token or a connection opens the home while its account has a second factor,
  read at each request: none is recorded on the token, unlike the provider (ADR 0057),
  since the factor belongs to the account and not to a session. A token is not issued for
  such a home to an account without one.
- **No lock-out.** An owner sets the rule only once their account has a second factor, as
  they set a provider only from a session signed in through it. And while a home of an
  account requires one, its last app or key cannot be removed: refused with the reason,
  as the rule of the provider refuses what would lock out the owner who sets it, rather
  than confirmed. A refusal leaves nobody locked out by mistake; the way through is to add
  another factor first, or to have an owner lift the rule. The app goes through the hook
  of django-allauth (`MFAAdapter.can_delete_authenticator`); a key, whose removal asks no
  hook, through the same address with a view of ours (`accounts.mfa.RemoveWebAuthnView`).
- **A provider is no second factor.** The code said nothing about it, so a sign-in through
  OIDC does not count: the provider may or may not have asked one, and HouseCairn cannot
  tell. **To review**: counting the `amr` claim of the provider (RFC 8176), when it says
  `mfa`, would let a home require a provider and a second factor without a factor kept
  here.
- **In the archive of a home, next to the provider.** `requires_second_factor` is a field
  of `home` in `data/homes.json`. It is added to format 4 without a new version, by the
  rule of ADR 0048 and 0093 for a field added later: optional at restore and in the JSON
  Schema, and an archive made before it, which lacks it, restores a home that requires
  none, as the migration left every home. A home restored, or copied, requires a second
  factor again, as it requires its provider; whoever restores it without a factor adds one
  from **Account security** to open it. Not in the sync protocol: like the provider, a
  phone neither reads nor writes it.

**One use per authenticator code, in the database.** `accounts.TotpStep` keeps, for each
account, the last 30-second step of an accepted code; never the code. The forms of
django-allauth that check a code (`MFA_FORMS`: sign-in, reauthentication) accept a code it
found valid only if its step is later than the one kept, by one conditional `UPDATE`, or
the `INSERT` of the first step under the primary key: two processes cannot both accept the
same code. The code that turns the app on is recorded as used too. django-allauth's own
cache mark stays, as a first refusal on the same process.

The step is recorded before the count of failed tries is cleared. The forms take over the
check of django-allauth (`BaseAuthenticateForm.clean_code`, a loop over the authenticators
of the account) rather than calling it: called first, it cleared that count as soon as it
found the code valid, so that a code used already but still valid, refused afterwards,
gave fresh tries against the limit of `login_failed`. A code refused as used is a failed
try, counted and signalled as any wrong code. The internal functions of django-allauth
this relies on (`check_rate_limit`, `yield_hotp_counters_from_time`, `hotp_value`) are
pinned by the lock file and covered by `tests/test_totp_used_once.py`; the installed
package is not modified.

## Consequences

- Two additive migrations: `homes.0009` adds the column with a database default,
  `accounts.0007` the table. No row is rewritten; going back drops them.
- One more query per check of a home (whether the account has a factor).
- A shared cache (`HOUSECAIRN_CACHE_URL`) is no longer needed for the one use of codes.
- The rule can be lifted by an owner only. A member who has no factor any more (an account
  made before the rule, a factor removed before it was set) adds one from **Account
  security**, which stays open whatever their homes require.

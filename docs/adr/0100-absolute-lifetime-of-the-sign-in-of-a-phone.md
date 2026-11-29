# 0100. A phone signs in again 90 days after its sign-in, however often it renewed

- Status: accepted for the maintainer, who reviews it with the pull request of this record.
- Date: 2026-11-29
- Related: [0078](0078-oauth-2-with-pkce-for-the-mobile-app.md) (OAuth 2 for the mobile app,
  whose [Lifetimes](0078-oauth-2-with-pkce-for-the-mobile-app.md#lifetimes) this record
  supersedes on one point), [0095](0095-session-lifetime-and-list-of-sessions.md) (the limits of
  a browser session), [0097](0097-account-scope-of-the-audit-log.md) (the log of an account)

## Context

ADR 0078 gave the refresh token of a phone an idle limit only: 90 days without use
(`REFRESH_TOKEN_EXPIRE_SECONDS`), and "a phone in use stays connected until it is revoked".
OWASP ASVS 5.0 V10.4.8 (level 2) asks that refresh tokens have an absolute expiration,
whatever their use, so that a refresh token copied from a phone does not open the account for
ever once it is renewed in its place.

django-oauth-toolkit 3.4.1 checks `REFRESH_TOKEN_EXPIRE_SECONDS` when a refresh token is
presented, from the expiry of the access token it was issued with
(`access_token.expires + REFRESH_TOKEN_EXPIRE_SECONDS`). With `ROTATE_REFRESH_TOKEN`, every
renewal makes a new pair: the count starts again at each rotation. The toolkit keeps the chain of
rotations as a `token_family`, but nothing in it bounds the age of the family, and its first
row can be deleted by `cleartokens` once it is revoked.

## Decision

- **The limit counts from the sign-in.** A connection (`AppConnection`) is made by the consent
  of the sign-in, its code is exchanged within a minute, and every rotation keeps it: its
  `created_at` is the start of the family. The phone must sign in again
  `HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS` days after it (the maintainer's decision: **90** by
  default). No column, no migration: the limit is read at each check, so a change of the
  variable applies to the phones already connected.
- **The variable is read as the limits of a session** (`session_limits.days_variable`): a whole
  number of days from 1 to 365, an empty value keeps 90, an invalid one keeps 90 and writes a
  warning at start-up. Environment only, as the limits of a session.
- **Through the toolkit's extension point.** `ConnectionValidator.validate_refresh_token`
  refuses a refresh token of a connection past its limit; oauthlib answers it as any refused
  grant, `400` with `{"error": "invalid_grant"}` (RFC 6749 section 5.2). The same check is made
  where a token is about to be made (`_still_usable`) and by `ConnectionAuthentication`: the
  access token issued just before the limit opens nothing after it (`401`), and the phone's
  renewal is then refused. The toolkit's idle limit stays as it is.
- **Expired, not revoked.** The connection stays listed, with **Expired on** and no **Edit**,
  until the person or the app revokes it. Revoking its refresh tokens at the limit was set
  aside: the phone's next try with its last token would then look like a reuse and revoke the
  connection under another name. The app, once signed in again, revokes the old connection
  itself.
- **One entry in the log of the account**, `appconnection.expired`, without an actor (the
  holder did nothing), with the name of the phone and the number of days; written the first
  time the limit refuses a renewal, with an identifier derived from the account and the
  connection, so that the phone's further tries add no row. The log of the account (ADR 0097)
  is where a person sees how they are signed in; the instance log, where the creation and the
  revocation of a connection go, would show the administrator when each person signed in.
- **No token in the logs.** oauthlib writes each access token it issues at the level `DEBUG`;
  its logger is held at `INFO` whatever `LOG_LEVEL` says.

## Consequences

- A refresh token copied from a phone works at most 90 days after the sign-in, however it is
  renewed; the phone signs in again in the browser about four times a year.
- The mobile app already answers any refused renewal with **Sign in again** and keeps its homes
  and its changes not sent: nothing changes in the app.
- A phone connected more than `HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS` days before the update signs
  in again at its next renewal.
- Lowering the variable ends at once the phones connected for longer; raising it gives back the
  phones expired since, if their last refresh token is still within the idle limit.

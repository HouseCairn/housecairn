# Account activity

The log of your own account, at `/me/activity/`, from **Account activity** on
[Security and sign-in](security-and-sign-in.md). Only you see it: neither the other
members of your homes nor the administrator of the instance can read it. Each line gives
what happened and when, the most recent first:

- each sign-in, and how: with the password, with a passkey, or through a sign-in
  provider (named); with the second factor used after the password, if any (the
  authenticator app, a recovery code or a passkey);
- each sign-out;
- the sign-ins refused because of a wrong password, or a wrong code of the second
  factor, counted by the hour: one line gives their number ("12 failed sign-ins: wrong
  password"), at the time of the first;
- the authenticator app added or removed, recovery codes created, replaced by new ones
  or removed, a passkey added or removed;
- the password changed, set (on an account that had none) or reset from the email link;
- a phone of the mobile app signed out because its sign-in reached its limit, 90 days by
  default, once per phone ([Connected apps](api-tokens.md#connected-apps)).

A line never holds what was typed: no password, no code, no address. It does not hold
the network address or the browser either: the email that announces a sign-in from a
new browser gives them (see [Email](../administration/email.md)).

The refused sign-ins of an hour make one line, whatever their number: whoever knows your
address and tries passwords cannot push your own sign-ins out of the list. After a few
wrong passwords the sign-in page refuses to check more for a while, and those refused
attempts are not counted. A sign-in refused for an address that has no account cannot
be in any account's log: the [log of the instance](instance.md) counts them by the
hour, without the addresses.

The log is deleted with your account. It starts with the version that brought it, with
nothing from before; while it is empty, the page says what will appear.

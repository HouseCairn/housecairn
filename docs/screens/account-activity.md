# Account activity

The log of your own account, from **Account activity** on [Security and
sign-in](security-and-sign-in.md). Only you see it, not the other members of your homes nor the
administrator. Each line gives what happened and when, the most recent first:

- each sign-in and how (password, passkey or a named sign-in provider), with the second factor
  used, and each sign-out;
- refused sign-ins (wrong password or wrong second-factor code), counted by the hour on one line
  ("12 failed sign-ins: wrong password");
- the authenticator app, recovery codes and passkeys added, replaced or removed;
- the password changed, set or reset from the email link;
- a phone of the mobile app signed out because its sign-in expired, once per phone ([Connected
  apps](api-tokens.md#connected-apps)).

A line never holds what was typed (no password, code or address), nor the network address or the
browser. A sign-in refused for an address with no account is in no account's log. The log is
deleted with your account; while it is empty, the page says what will appear.

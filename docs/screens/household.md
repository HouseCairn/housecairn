# Household and roles

The people of a home and what each may do, at `/h/<home id>/household/`. Open
it from the page of the home. People are listed by their [display name](profile.md); their
address is on their own page. Every member sees the list; only managers invite
people, change roles and set the sign-in rule.

## Roles

| Role | What it allows |
| --- | --- |
| Manager | Everything, the household included: invite, change roles, remove members. |
| Member | Tasks, projects, marking work done. |
| View only | Sees the home and changes nothing: for a tenant or a contractor. |

A home always keeps at least one manager: the last manager can neither change
their own role nor leave. Make someone else manager first.

## Invite someone

Enter the person's email address and the role they get, then **Invite**.

- When the instance sends email, the invitation goes to that address, with a
  link that works once. The link is not shown to you. If the mail server does
  not answer, the invitation is kept and the page says the email could not be
  sent: use **Send again** later.
- When it does not, the page shows the link once: pass it on yourself, by a
  channel you trust. That link cannot create an account (see below).

The link expires after seven days by default. Under **Pending invitations**,
**Send again** makes a new link and a new expiry (the previous link stops
working) and **Revoke** cancels the invitation. An invitation does not say
whether the address already has an account on the instance.

The invited person opens the link, then joins with their account, or creates
one if they have none: an invitation is the way in when the instance does not
let anyone sign up. Only an account with the invited address can accept it.
A link that went by email creates the account and verifies the address. A
link you handed over yourself, because the instance sends no email, creates
nothing: the person signs in with the invited address, or an administrator
creates the account first. One invitation at a time per address.

## Activity log

The **Activity log** tab, for managers, lists who did what in this home. See [Activity log of a
home](audit.md).

## Sign-in rule

When the instance offers single sign-on, a manager can require that members
open this home only after signing in through one of its providers, such as
Company SSO. A password, a passkey or an API token alone then no longer opens
the home, except a token created from a session signed in through that
provider ([API tokens](api-tokens.md)). Set the rule from a session signed in
through that provider; the
homes list marks the homes it locks. If the instance stops offering that
provider, the page that asks for it offers managers **Remove the sign-in
requirement**.

## Second factor

A manager can require that members open this home only if their account has a second
factor: an authenticator app or a passkey. Recovery codes alone do not count. The rule
holds for every role, view-only members included, and for every way in: the screens, the
API and its tokens, the connected phones and the export. A home that requires a second
factor is left out of the [calendar feed](../guides/calendar.md), whose address proves no
second factor.

- A member without one who opens the home is sent to **Account security** to add one,
  with the reason; their other homes and their account stay open, and they can still
  leave the home. The homes list marks the home **Second factor required**.
- A manager sets the rule only once their own account has a second factor, so that they
  cannot lock themselves out; on this tab, or by the API from a session signed in
  (`requires_second_factor`), never with an API token.
- While a home requires one, the last authenticator app or passkey of a member cannot be
  removed: the member adds another one first, or a manager lifts the requirement on this
  tab, which lets the member remove it.

Setting and lifting the rule are written in the [audit log](audit.md). A sign-in through
a provider is no second factor of its own
([ADR 0098](../adr/0098-second-factor-required-per-home.md)).

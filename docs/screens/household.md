# Household and roles

The people of a home and what each may do, opened from the [home](home.md), by [display
name](profile.md). Every member sees the list; only managers invite, change roles and set the
sign-in rules.

**Manager** does everything, members included. **Member** works on tasks and projects and marks
work done. **View only** sees everything, changes nothing and can report a problem. The last
manager can neither change their role nor leave.

## Invite someone

Enter the email address and the role, then **Invite**. The invitation goes by email with a link
that works once; when the server sends no email, the page shows the link once and you pass it on yourself. If the email cannot be sent, the invitation is kept: use **Send again** later. Under **Pending invitations**, **Send again** makes a new link (the old one stops
working) and **Revoke** cancels it. The link expires after seven days by default.

## Sign-in rule

When the server offers single sign-on, a manager can require that members open the home only after
signing in through one of its providers. A password or a passkey alone then no longer opens it; the rule is set from a session signed in through that provider. If
the server stops offering the provider, managers get **Remove the sign-in requirement**.

## Second factor

A manager can require that members open the home only if their account has a second factor: an
authenticator app or a passkey (recovery codes alone do not count). A member without one is sent
to **Account security** to add one, and can still leave the home. A manager sets the rule once
their own account has one. While it is on, a member cannot remove their last app or passkey, and
the home is left out of the [calendar feed](../guides/calendar.md).

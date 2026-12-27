# Sign-in

The form, with your email address and password, and under it one button per single sign-on
provider, if the server has one. After signing in you arrive on [To do](today.md) (see the [start
page](start-page.md)), or back on the page that asked you to sign in. The welcome message names
you by your display name, never your address.

## With a passkey

There is no passkey button. Tap or click the email field: if you registered a passkey for this
server, your browser lists it among the suggestions, and choosing it signs you in. A browser
without that feature shows **Use a passkey** under the field as soon as you type. Register a
passkey from **More**, **Account security**, **Security keys**; tick *Passwordless* if it should
be enough on its own.

## With single sign-on

When the administrator has set up an OpenID Connect provider ([Single
sign-on](../administration/oidc.md)), a button reads *Continue with* and the provider's name, for
example *Continue with Company SSO*.

## Forgotten password

*Forgot your password?* appears under the password field only when the server can send email.
Without it, the administrator has to set a new password. A link to sign up appears only when
sign-up is open.

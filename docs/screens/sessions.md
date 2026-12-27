# Sessions

The browsers where you are signed in, from [Security and sign-in](security-and-sign-in.md). Each
row is a session: the browser and the system it runs on, when it signed in and its last activity.
The session you are using is marked **This device** and comes first. You only ever see and end
your own sessions.

- **Sign out** on a row ends that session: the browser is signed out at its next request.
- **Sign out all other sessions** ends every session but the one you are using.

A session ends by itself after 7 days without use, and 30 days after its sign-in in any case,
whether or not you ticked **Remember me**; the administrator may set other limits ([Sessions](../administration/settings.md#sessions)).
Changing or resetting your password, and adding or removing a passkey, an authenticator app or
recovery codes, end all your other sessions.

The phones of the mobile app and the API tokens are not sessions: revoke them under [API
tokens](api-tokens.md).

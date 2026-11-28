# Sessions

The browsers where you are signed in, at `/accounts/sessions/`, from
[Security and sign-in](security-and-sign-in.md).

Each row is a session: the browser and the system it runs on, when it signed in and its last
activity. The session you are using is marked **This device**, and comes first. The address of a
browser is not kept, so it is not shown.

- **Sign out** on a row ends that session: the browser is signed out at its next request.
- **Sign out all other sessions** ends every session but the one you are using.

You only ever see, and end, your own sessions. To end the one you are using, sign out.

**When a session ends by itself.** After 7 days without use, and 30 days after its sign-in in any
case, whether you ticked **Remember me** or not; the administrator of the instance may set other
limits ([Sessions](../administration/settings.md#sessions)). Changing or resetting your password,
and adding or removing a passkey, an authenticator app or recovery codes, end all your other
sessions.

**Not sessions.** The phones of the HouseCairn mobile app and the API tokens are under
[API tokens and connected apps](api-tokens.md): ending your sessions does not disconnect them.
Revoke a phone or a token there.

On a demonstration instance, the public accounts are shared: the list shows your own session
only, and the other visitors' cannot be ended.

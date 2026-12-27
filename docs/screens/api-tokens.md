# API tokens

The tokens that let another tool, such as Home Assistant, use HouseCairn for you (**More**, then
**API tokens**). A token acts as you, in the homes you choose and with the rights you give it,
never more than your role. The list shows name, rights, homes, dates and expiry, never the value;
an expired token stays listed, marked **Expired on**. **Create a token** asks for:

- **Name**: what it is for, for example Home Assistant.
- **What it may do**: **Read** (the default), **Write** and **Post events**. They do not include
  each other.
- **Homes**: the homes it opens. A home that requires a sign-in provider can be ticked only after
  signing in through it (**Continue with** that provider). The token is bound to that provider: if a manager requires another one, it stops opening the home.
- **Expires after**: 30 days, **90 days** (the default) or 1 year. There is no token without an
  expiry.

**Create the token** shows the value once, with **Copy**. Nobody can read it again: if you lose
it, revoke the token and create another. **Revoke** asks first; the tool loses its access at its next request, for good. Going back with the browser's back button gives a new form: sending it creates a second token, which you revoke.

## Connected apps

The same page lists each phone you connected with the HouseCairn mobile app: name, homes, dates
and expiry. To connect one, type the server's address in the app; the phone's browser opens
**Connect the HouseCairn mobile app**, where you tick the homes it may see and change, then **Connect** (or **Cancel**). Each connection sends you an email: if it was not you, revoke the phone and change your password.

- **Edit** changes the name, the homes and **May create homes** (shown when the app asked for it). **Revoke** disconnects the phone at its next request;
  connect it again if needed. The same happens if a renewal key of the phone is presented twice: one of the two is not your phone.
- A phone signs in again 90 days after it was connected: the list says **Expired on** that day,
  and the phone shows **Sign in again** and keeps what it has not sent yet.

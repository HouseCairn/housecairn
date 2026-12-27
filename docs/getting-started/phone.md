# Use HouseCairn on a phone

There are three ways to use HouseCairn on a phone. Pick the one that fits.

| Way | What you need | Good for |
| --- | --- | --- |
| The web page, installed on the home screen | A server with HTTPS | Android and iPhone, nothing to download |
| The app alone | The iOS app (beta) | Using HouseCairn on one phone, without a server |
| The app linked to your server | The iOS app (beta), and a server that allows it | A household that shares one server |

## Install the web page on the home screen

HouseCairn installs on a phone's home screen like an app. It opens in its own window, without
the address bar. To do and the task list of your home stay readable without a connection. Your
server must use HTTPS.

### Android

1. In Chrome, Edge or Firefox, open the address of your server and sign in.
2. Choose **Install app** (Chrome and Edge, at the bottom of the screen or in the ⋮ menu) or
   **Install** (Firefox, in the ⋮ menu).

HouseCairn then appears with the other apps.

### iPhone and iPad

1. In Safari, open the address of your server and sign in.
2. Tap **Share**, then **Add to Home Screen**, then **Add**.

The name under the icon is the name of the server.

## Use the iOS app

[Join the iOS beta via TestFlight](https://testflight.apple.com/join/eygTuxTT). You need an
iPhone with TestFlight. The installation above works without it.

### The app alone

The app works on its own on the phone, with nothing to install on a server. Choose this way
when you want HouseCairn for yourself on one phone.

### The app linked to your server

1. On the first screen, choose **My HouseCairn server**.
2. Type the **Address of the server**.
3. Sign in on the page of your server.

A server allows the mobile app by default. If it does not, the app says so, and the person who runs the server turns **Mobile app** back on in [Settings](../administration/settings.md#mobile-app). A phone you
connected is listed under [Connected apps](../screens/api-tokens.md#connected-apps), where you
can **Revoke** it.

## Without a connection

With the installed web page, To do and the task list of your home are kept on the phone each time you open them with a connection. Without one, they show as they were then, under the banner **Offline: data from**
followed by the date and time.

- The buttons that change something, such as **Done** and the forms, are off until the
  connection is back.
- Nothing is saved for later. Any other page shows that it was not saved.
- If the connection drops just after a tap on **Done**, the page says **Could not reach the
  server. Reload the page to see whether it was saved.** The server may have done the work
  before the answer was lost. Reload the page, and tap again only if the task is still there.

What is kept belongs to you alone. Signing out deletes it, and so does another person signing
in on the same phone. The other homes are never kept, only the one you opened last.

# Install on a phone

HouseCairn installs on a phone's home screen like an app: it opens in its own window,
without the address bar, and To do and the task list of your home stay readable without
a connection. Your server must use HTTPS.

## Android

In Chrome, Edge or Firefox, open the address of your instance and sign in. The browser
offers **Install app** (Chrome and Edge, at the bottom of the screen or in the ⋮ menu) or
**Install** (Firefox, in the ⋮ menu). HouseCairn then appears with the other apps.

## iPhone and iPad

In Safari, open the address of your instance and sign in. Tap **Share**, then **Add to
Home Screen**, then **Add**. The name under the icon is the name of the instance.

## iOS app (TestFlight beta)

[Join the iOS beta via TestFlight](https://testflight.apple.com/join/eygTuxTT) (iPhone, TestFlight required). The
installation above works without it.

The app works on its own on the phone, with nothing to install on a server. To use it with
your server, choose **My HouseCairn server** on the first screen, type the **Address of the
server**, then sign in on the page of your server. The server must allow the mobile app
([Mobile app](../administration/settings.md#mobile-app)); if it does not, the app says so.

## Without a connection

To do and the task list of your home are kept on the phone each time you open them with a
connection. Without one, they show as they were then, under the banner **Offline: data
from** followed by the date and time; the buttons that change something, **Done** and the
forms, are off until the connection is back. Nothing is saved for later. Any other page
shows that it was not saved. If the connection drops just after a tap on **Done**, the
page says **Could not reach the server. Reload the page to see whether it was saved.**:
the server may have done the work before the answer was lost, so reload the page and tap
again only if the task is still there.

What is kept belongs to you alone: signing out deletes it, and so does another person
signing in on the same phone. The other homes are never kept, only the one you opened last.

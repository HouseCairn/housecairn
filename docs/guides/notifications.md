# Notifications

HouseCairn reminds you of your tasks through the service you already read, among more than a hundred
that [Apprise](https://github.com/caronc/apprise) can reach: messaging (Telegram, Signal, Matrix,
Microsoft Teams, Rocket.Chat, Zulip...), push notifications (ntfy, Gotify, Pushover, Pushbullet,
Bark...), text messages (Free Mobile, SFR, Twilio...), email, and services you host yourself.

## Before you start

Notifications are off on a new server: the administrator turns them on (see
[Settings](../administration/settings.md)). Reminders are then looked for every five minutes. Links
to tasks need the public address of the server: without it, a message has no link.

## Add a channel

Open **More**, then [Notifications](../screens/notifications.md). Give the channel a name and its
address. Some examples, with `example.com` standing for your server:

| Service | Address |
| --- | --- |
| ntfy | `ntfys://ntfy.example.com/my-topic` |
| Gotify | `gotifys://gotify.example.com/app-token` |
| Telegram | `tgram://123456789:bot-token/111222333` |
| Signal (signal-cli REST API) | `signals://signal.example.com/+15555550100/+15555550101` |
| Matrix | `matrixs://user:password@matrix.example.com/#room:example.com` |
| Email | `mailtos://user:password@mail.example.com?to=me@example.com` |

For Telegram, put the token that BotFather gave the bot (digits, a colon, then letters) and the
number of the chat. For Signal, put the number registered with signal-cli, then the number to send
to, both in international format. The Apprise documentation lists the options of each service.

Then open the channel and **Send a test message**. The answer shows a few seconds later (reload if
it does not change). If nothing arrives, check the address: the screen does not repeat the error of
the service, since it may carry your secrets. HouseCairn waits at most eight seconds per channel; a
slower service counts as not reached.

The address is encrypted, never shown again and never exported. Some addresses are refused: services
that would run something on the server, write to its logs or open a raw connection; generic webhooks
(`json://`, `xml://`, `form://`); options that make the server read a file or add headers or fields
to the request (`+name`, `-name`, `:name`); and addresses of the server itself or of a cloud
metadata service.

Addresses on a private network, such as a ntfy or a Gotify on your local network, are refused too,
unless the administrator turns on **Channels on the local network** (see
[Hardening](../administration/hardening.md)). A name that leads to one is refused when a message is
sent, and **Send a test message** then says so.

## Pick a service

The [Notifications](../screens/notifications.md) screen lists every service accepted, by type
(messaging, push, text messages, email, self-hosted, on-call), with an example address and a link to
its page in the Apprise documentation. Some services are not offered: Home Assistant, generic
webhooks, social networks that publish a public post (Mastodon, Bluesky, X...), and services that
need a file on the server or that do not speak HTTP or SMTP.

Where your reminders go depends on the service. A self-hosted service, or one whose address names
its server (ntfy, Matrix, Mattermost...), sends to that server. Free Mobile, SFR, Brevo and a few
others are providers in the European Union. Most other services send to their provider, outside the
European Union or without saying where. The screen says so for each service.

## On this device

Reminders and problem reports can appear on your phone or computer as notifications, with no other
application, through the push service of your browser. The administrator of the server turns on
**Notifications on the device** first.

Then a banner at the top of [To do](../screens/today.md) asks **Receive the reminders on this
device?**, in the browser and in the installed application.

1. Select **Turn on**. The browser asks whether the site may show notifications: allow it.
2. The device is added with a name made from the browser (*Chrome on Android*, *iPhone*). Rename it
   in [Notifications](../screens/notifications.md) if you like.
3. Open the device in the list and **Send a test notification**.

**Later** hides the banner for seven days. **Do not ask again** hides it in this browser for good.
If you refused the permission, the browser does not ask a second time: allow notifications for the
site in the browser settings, then select **Receive on this device** in
[Notifications](../screens/notifications.md).

On an iPhone or an iPad (iOS 16.4 or later), install the application first: in Safari, **Share**,
then **Add to Home Screen**, then open it from the home screen. Android and computers need no
installation.

The message is encrypted for your device: the push service of the browser (Google, Mozilla, Apple or
Microsoft, some outside the EU) sees when a message is sent, not what it says. By default the text
is **discreet**: it says only that a task is due or a problem was reported, with no title and no
name of a home, so nothing shows on a locked screen.

To stop, open the device and select **Stop notifications on this device**. Signing out does not stop
them: on a shared computer, stop them first. Deleting your account removes your devices.

## Choose when

A reminder gives the title of the task, the home, the due date and a link: nothing else of the task
leaves HouseCairn. It goes to the person the task is assigned to. When nobody is, or that person
cannot receive it (they only read the home now, have no channel on, or their account is
deactivated), it goes to every member of the home who may change it and has a channel on. View only
members receive nothing.

- The first reminder comes one day before the due date by default, from 08:00 in your time zone.
  Change both in **Reminders**.
- A follow-up then comes every day for a high priority, every three days for a normal one, every
  week for a low one, until the task is done or skipped. Postponing it stops them until the new
  date.
- **Quiet hours**: nothing is sent between the two times. What was due goes out at their end.
- **Daily summary**: one message a day with every task to remind, instead of one each. Turned on
  before the time of reminders, the first one comes at that time.

A home that a Manager [archived](../screens/home.md) sends no reminder and no alert of a new report.
They resume when it is brought back.

Each reminder is sent once. When a service fails, the reminder is not sent again; the next follow-up
is.

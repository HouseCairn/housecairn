# Notifications

Where and when your reminders go (**More**, then **Notifications**). Everything here is yours alone,
even an administrator does not see it. When the server has notifications off, the screen says so.

## Channels

- **Add a channel** takes a name and an Apprise address, such as `ntfys://ntfy.sh/my-topic` (see the
  [guide](../guides/notifications.md)). The address is kept encrypted and never shown again. A message to an address on a private network is not sent unless an administrator allows it.
- **Send a test message** sends a real message in the background (five a minute); the screen then
  says "sent" or "could not be sent".
- **Enabled** turns a channel off without deleting it. **Delete the channel**: to change an address,
  delete it and add another.

## On this device

Shown when the server has [notifications on the device](../guides/notifications.md#on-this-device).
**Receive on this device** adds this browser and asks its permission only then. A device can be
tested (**Send a test notification**) or stopped (**Stop notifications on this device**). The address of the device and its keys are kept encrypted.

## Reminders

- **First reminder (days before)**: from 0 (the day itself) to 30; one by default.
- **Time of reminders**: from this time; 08:00 by default.
- **Quiet hours from** and **until**: nothing is sent in between; give both or neither. **Daily summary**: one message a day.
  **Weekly recap of what is late**: on Monday, your tasks more than 14 days late.
- **Time zone** of these times; empty, the time zone of the server.

**Download my notification settings** gives your channels (never the address) and preferences as a
file. Messages follow your [display preferences](display-preferences.md).

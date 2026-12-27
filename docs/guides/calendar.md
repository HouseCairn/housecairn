# Calendar and feeds

HouseCairn shows your tasks in a [calendar](../screens/calendar.md) and publishes them as a calendar
feed (iCalendar), so the calendar you already use can show them.

## Create a feed

Open **More**, then **Calendar in another application**, and press **Create** for a home or for all
your homes. Copy the address that appears: it is shown once. It looks like
`https://housecairn.example.com/calendar/feed/<secret>.ics`. It uses the public address of the
server when the administrator has set one (see [Settings](../administration/settings.md)). Without it, the address is the one of the page you are on, which your calendar application may not reach.

The feed is **read only** and **updates by itself** as tasks change. Each application checks at its
own pace: HouseCairn suggests every six hours, and applications may ignore it. Google Calendar can
take many hours to show a change. On the HouseCairn side a change shows at once, within five minutes
at most.

## What a feed holds

For each task of the homes in the feed, from 30 days ago to one year ahead: its title, home, room,
date, status (planned, done, postponed, skipped, forecast) and a link to the task. The date is an
all-day event. It holds no note, cost, procedure, file, person or email address, and it opens this
feed and nothing else.

An event keeps its identity when the task moves on, so your calendar updates it instead of adding a
new one. One case makes a new event: a task that repeats a set time after the last one, done on a
day other than its due date, gets a next date that was not the forecast one.

The feed of a home that a Manager [archived](../screens/home.md) keeps its address but holds no
event, and the combined feed leaves it out. The events come back when the home is brought back. An
archived home offers no **Create**: bring the home back first. A feed it already has keeps its line,
to get a new address or revoke it.

The feed follows the time zone you chose in [Notifications](../screens/notifications.md) (the one of
the server when empty) and the language of your [display
preferences](../screens/display-preferences.md).

## Subscribe

These steps come from the documentation of each application. They have not been tried on every one.

- **Google Calendar**: on a computer, **Other calendars**, **+**, **From URL**, paste the address.
- **Apple Calendar**: on a Mac, **File**, **New Calendar Subscription**, paste the address, and
  choose how often to refresh. On an iPhone, **Settings**, **Calendar**, **Accounts**, **Add
  Account**, **Other**, **Add Subscribed Calendar**.
- **Thunderbird**: **New Calendar**, **On the Network**, paste the address, format **iCalendar
  (ICS)**. No credentials: the secret is in the address.
- **Home Assistant**: **Settings**, **Devices & services**, **Add integration**, **Remote
  Calendar**, paste the address. Home Assistant leaves out canceled events (a skipped task does not
  appear) and checks every 24 hours, so a change reaches it with that delay. A task done stays in
  the feed with `[Done]` before its title. This setup was not tested.

## Keep it secret

- The address is the only credential: do not post it, and prefer one feed per person.
- Your reverse proxy may log the address too: turn off its access log for `/calendar/feed/` (see [Reverse proxy](../administration/reverse-proxy.md)).
- **New address** on **Calendar feeds** stops the old one. **Revoke** deletes the feed.
- A feed stops working when the person leaves the home, when their account is deactivated or
  deleted, or when the home is deleted.
- A home that requires a sign-in provider or a second factor has no feed, since the address cannot
  prove either.
- If a log held the address, treat it as leaked and make a new one.

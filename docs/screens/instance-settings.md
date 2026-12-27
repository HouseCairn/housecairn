# Instance settings

The settings of the instance, reached from **Instance administration**. Administrators only;
anyone else gets a 404. The index has one line per section, then **Server**. Each section has its
own page and one button that saves only its own settings, such as **Save the rate limits**. Each
setting is paired with an environment variable (see [Settings](../administration/settings.md)):

- **Editable**: no variable sets it; **Restore the default** appears once changed.
- **Locked**: a variable sets it. The field is read-only and shows the value in force and the
  variable's name.
- **Secret** (the SMTP password): write only. Leave the field empty to keep the stored one.

Sections: **Public address**, **Name, language and time zone**, **Sign-up** (open sign-up, allowed
and blocked domains, anti-robot work), **Invitations** (lifetime), **Outgoing email** (**Test the connection to the mail server** sends nothing), **Rate limits** ([Rate limits](../administration/rate-limits.md)) and
**Files of a home** (largest file, space and number of files). Then come the sections below, and last **Server**, which lists the variables that stay in the environment.

- **Notifications**: reminders on or off for the instance (off by default), checked every 1 to 60 minutes, and notifications on the device (off by default) ([Notifications](../guides/notifications.md)).
- **Channels on the local network** (off by default): channels may send to private addresses, for
  a ntfy or a Gotify next to the instance; any account can then make the server call such an
  address ([Hardening](../administration/hardening.md)).
- **Projects** (**Preview of inspiration links**, off by default): the server reads a link's page once to find
  its title and picture ([Projects and quotes](../guides/projects.md)), on public addresses only.
- **Barcodes** (**Online lookup of barcodes**, off by default): a scanned code is sent to Open Products Facts, then Open Food Facts ([Barcodes](../administration/barcodes.md)).
- **Mobile app** (on by default): off, no phone can connect or sync ([Connected
  apps](api-tokens.md#connected-apps)).

Saving asks you to have signed in within the last five minutes.

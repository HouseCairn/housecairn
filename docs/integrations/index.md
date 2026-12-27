# Integrations

HouseCairn works fully without any integration. Each one is optional and off by
default. Wherever possible, the other tool pushes to HouseCairn (webhooks) rather than
HouseCairn holding its token.

- **Home Assistant**: the
  [Home Assistant app](https://github.com/HouseCairn/home-assistant-addons)
  runs HouseCairn inside Home Assistant and opens it in the sidebar.
  The [integration](https://github.com/HouseCairn/home-assistant-housecairn),
  installed with HACS, shows the tasks of a home as sensors and a to-do list, and
  marks a task done. It uses a HouseCairn token. HouseCairn never holds a Home Assistant
  token. Home Assistant can also send the counter of a device (hours of a heat pump, cycles of
  a machine) to a task that repeats by use, with a token that can only post events
  ([Connect Home Assistant](../i-want/home-assistant.md)). The counter should only go up: a
  value lower than the last one is read as a reset, and counts in full.
- **Notifications**: reminders go to the services people already read, through
  [Apprise](https://github.com/caronc/apprise). More than a hundred services are
  supported, each one reviewed, from Telegram, Signal and Matrix to ntfy, SMS gateways and
  email (see [Notifications](../guides/notifications.md)). Home Assistant is not one of them:
  it would need a Home Assistant token.
- **Paperless-ngx**: a workflow of Paperless sends each document it adds or changes to
  HouseCairn. HouseCairn keeps it as a paper of a piece of equipment or of the home: its
  number, its title and its type, never the file. HouseCairn holds no Paperless token and
  never calls Paperless. The link of a paper opens the document there. The set-up is below.
- **Sure** (actual spending): planned.

## Paperless-ngx

This is done once for a home. It needs Paperless-ngx 3.4.0 or later, the first version whose
webhook action can send the custom fields of a document.

1. **In HouseCairn**, a manager opens **More › Advanced settings › Paperless-ngx**. Give the
   address of Paperless (for example `https://paperless.example.com`), tick **Receive
   documents from Paperless-ngx** and save. The page then shows the address of the webhook.
2. **Make a token** for this home, with **Post events** only
   ([API tokens](../screens/api-tokens.md)). It lets Paperless send documents and read
   nothing of the home.
3. **In Paperless**, add a custom field named `HouseCairn`, of type URL. On a document, paste
   the address of the page of the piece of equipment, or of the home, as your browser shows it.
4. **In Paperless**, make a workflow with the triggers **Document added** and **Document
   updated**. A filter on the custom field `HouseCairn` keeps the other documents out. Give it
   one action, **Webhook**:
   - URL: the address that the page of step 1 shows;
   - **Use parameters**, sent as JSON: `document` = `{{ doc_id }}`, `title` = `{{ doc_title }}`,
     `target` = `{{ custom_fields | get_cf_value("HouseCairn", "") }}`, and, if you want, `kind`
     (`invoice`, `manual`, `warranty`, `proof` or `other`; anything else is left unset);
   - header `Authorization` = `Bearer ` followed by the token of step 2;
   - **Include document** off: HouseCairn refuses a file.

A document sent again is the same paper. Its title, type and place follow Paperless, and
nothing is added. A document with no `HouseCairn` field, or with the address of another home,
is refused and leaves nothing.

Paperless must reach HouseCairn by its own address, not through the sidebar of Home Assistant.
If Paperless refuses to call a local address, see its settings
`PAPERLESS_WEBHOOKS_ALLOW_INTERNAL_REQUESTS` and `PAPERLESS_WEBHOOKS_ALLOWED_PORTS`.

If you take a paper away in HouseCairn, the document stays in Paperless. The paper comes back
the next time Paperless sends the document, at its next change. To keep it out, empty its
`HouseCairn` field in Paperless, or narrow the filter of the workflow. A document deleted in
Paperless stays as a paper until you take it away in HouseCairn, since Paperless sends nothing
on deletion.

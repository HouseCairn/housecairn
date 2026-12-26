# Integrations

HouseCairn works fully without any integration. Each one is optional and off by
default. Wherever possible, the other tool pushes to HouseCairn (webhooks)
rather than HouseCairn holding its token.

- **Home Assistant**: the
  [Home Assistant app](https://github.com/HouseCairn/home-assistant-addons)
  runs HouseCairn inside Home Assistant and opens it in the sidebar (ingress).
  The [integration](https://github.com/HouseCairn/home-assistant-housecairn),
  installed with HACS, shows the tasks of a home as sensors and a to-do list and
  marks a task done. It uses a HouseCairn API token; HouseCairn never holds a
  Home Assistant token. An automation of Home Assistant can send the counter of a device
  (hours of a heat pump, cycles of a machine) to a task by use, with a token that has the
  `events` scope only ([API](../api/index.md), [ADR 0113](../adr/0113-tasks-that-come-back-by-use.md)).
  Send a counter that only goes up: a value lower than the last one is read as a reset, and
  counts in full.
- **Notifications**: reminders go to the services people already read, through
  [Apprise](https://github.com/caronc/apprise): more than a hundred services, each one
  reviewed, from Telegram, Signal and Matrix to ntfy, SMS gateways and email (see
  [Notifications](../guides/notifications.md)). Home Assistant is not one of them: it would
  need a Home Assistant token.
- **Paperless-ngx**: a workflow of Paperless sends each document it adds or changes to
  HouseCairn, which keeps it as a paper of a piece of equipment or of the home: its number,
  its title and its type, never the file. HouseCairn holds no Paperless token and never calls
  Paperless; the link of a paper opens the document there. Set up below,
  [ADR 0114](../adr/0114-documents-of-paperless-ngx-pushed-by-a-workflow.md).
- **Sure** (actual spending): planned.

## Paperless-ngx

What it takes, once, for a home (Paperless-ngx 3.4.0 or later, the first version whose
webhook action can send the custom fields of a document):

1. **In HouseCairn**, a manager opens **More › Advanced settings › Paperless-ngx**, gives the
   address of Paperless (for example `https://paperless.example.com`), ticks **Receive
   documents from Paperless-ngx** and saves. The page then shows the address of the webhook.
2. **An API token** for this home, with **Post events** only
   ([API tokens](../screens/api-tokens.md)): it lets Paperless send documents and read
   nothing of the home.
3. **In Paperless**, a custom field named `HouseCairn`, of type URL. On a document, paste the
   address of the sheet of the piece of equipment, or of the home, as your browser shows it
   (`https://housecairn.example.com/h/<home id>/items/<item id>/`); the id of either works
   too.
4. **In Paperless**, a workflow with the triggers **Document added** and **Document updated**
   (a filter on the custom field `HouseCairn` keeps the other documents out), and one action
   **Webhook**:
   - URL: the address the page of step 1 shows,
   `https://housecairn.example.com/api/v1/homes/<home id>/paperless/webhook/`;
   - **Use parameters**, sent as JSON: `document` = `{{ doc_id }}`, `title` = `{{ doc_title }}`,
     `target` = `{{ custom_fields | get_cf_value("HouseCairn", "") }}`, and, if you want, `kind`
     (`invoice`, `manual`, `warranty`, `proof` or `other`; anything else is left unset);
   - header `Authorization` = `Bearer ` followed by the token of step 2;
   - **Include document** off: HouseCairn refuses a file.

A document sent again is the same paper: its title, type and place follow Paperless, and
nothing is added. A document with no `HouseCairn` field, or with the address of another home,
is refused (400) and leaves nothing. Paperless must reach HouseCairn by its own address, not
through the sidebar of Home Assistant; if Paperless refuses to call a local address, see its
settings `PAPERLESS_WEBHOOKS_ALLOW_INTERNAL_REQUESTS` and `PAPERLESS_WEBHOOKS_ALLOWED_PORTS`.
Taking a paper away in HouseCairn leaves the document in Paperless, and the paper comes back
the next time Paperless sends the document (at its next change); to keep it out, empty its
`HouseCairn` field in Paperless, or narrow the filter of the workflow. A document deleted in
Paperless stays as a paper until it is taken away in HouseCairn, since Paperless sends nothing
on deletion.

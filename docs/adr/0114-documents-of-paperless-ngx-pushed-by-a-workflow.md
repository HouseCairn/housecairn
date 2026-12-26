# 0114. Documents of Paperless-ngx, pushed by a workflow

- Status: accepted
- Date: 2026-12-26
- Completes: [0106](0106-papers-are-attachments-with-a-target-and-a-type.md) (papers are
  attachments) and [0007](0007-authentication-and-api-tokens.md) (scoped API tokens)

## Context

Many homes that run HouseCairn already keep their invoices, manuals and warranties in
Paperless-ngx. Copying them into HouseCairn would make two places for one document, and an
upload by hand for each. The rules of the project say the other tool pushes rather than
HouseCairn holding its token, and that each connector is optional and off by default.
Paperless-ngx has workflows, whose **Webhook** action sends a request with the number, the
title and the custom fields of a document when it is added or changed. The parameters of that
action read the number (`doc_id`) from version 3.0.0 and the custom fields from version 3.4.0,
which is therefore the oldest one this connector works with.

## Decision

**Paperless pushes; HouseCairn keeps the number of the document, never the file.**

- **The connection** is per home, `PaperlessConnection`: off by default, turned on by a manager
  signed in (`PUT` and `PATCH` refuse a token), with the address of Paperless, which the papers
  link to (`<address>/documents/<number>/details`). HouseCairn never calls that address and
  holds no Paperless token: the link is opened by the browser of the person reading. Turning
  it on or off is in the log of the home. It lives in Advanced settings, in the Home group.
  Never turned on, it shows nowhere else; turned off after use, the papers already received
  stay and nothing new comes in.
- **The webhook**, `POST /api/v1/homes/<id>/paperless/webhook/`, takes `document`, `target`
  and, optionally, `title` and `kind`, as JSON or as a form, and never a file (a multipart body
  is refused, so **Include document** cannot copy one in). A token with the `events` scope is
  enough, as for the readings of ADR 0113: the token kept in Paperless reads nothing of the home
  and its answer holds the paper only (`id`, `document`, `created`). The member of the token must
  be able to write; the home must not be archived; a home that does not receive documents
  answers 403 `paperless_off`.
- **The target** is the address of the sheet of a piece of equipment or of the home, kept in a
  custom field of the document in Paperless (`HouseCairn`, of type URL), or the id of either.
  The path is matched against the routes of the application from each of its parts in turn
  (the prefix of a proxy that the server does not see comes first), and the home it names must
  be this one; a target of more than 2 000 characters or 24 parts names nothing. Anything else,
  and anything of another home, is the same 400: it tells nothing of what exists.
- **A document is one paper of a home** (`PaperlessDocument`, unique on the home and the number
  while it is not deleted). Paperless sends it again at each change: the same row follows its
  title, type and place, and nothing is added, so a retry or two workflows that fire together
  are harmless (the race on the unique constraint is caught and read again).
- **Values from outside are cleaned, not trusted.** The number runs from 1 to 2 147 483 647
  (`true`, decimals and text refused); the title loses its control and direction characters and
  is cut to the 128 characters Paperless itself allows; `kind` is one of the types of a paper,
  whatever its case, and anything else (the document type of Paperless, "Invoice") is left
  unset rather than refused, so that a workflow does not lose documents for it.
- **Where they show**: in the **Papers** block of the piece of equipment or of the home, after
  the files, with *Paperless-ngx* on the line and a link that opens in a new tab with
  `rel="noopener noreferrer nofollow"`. A paper of Paperless counts in the limit of 30 papers of
  ADR 0106. **Take away** removes it; the document stays in Paperless, which HouseCairn never
  changes, and the paper comes back the next time Paperless sends the document, unless its
  `HouseCairn` field has been emptied there. The papers of a piece of equipment go with it.
- **Why not `Attachment`.** ADR 0106 left `Attachment.paperless_id` as room for this lot. A
  reference has no file, while every reader of `Attachment` expects one: the file response,
  the export of files, the thumbnails, and above all the sync protocol, whose file references
  a phone would try to download. A table of its own keeps all of them as they are;
  `paperless_id` stays unused, for a file whose original is in Paperless.
- **Data**: both tables are in the export and the restore (`paperless_connections`,
  `paperless_documents`, absent from an archive of before, which restores none); neither is in
  the sync protocol.

## Consequences

- A home that uses Paperless sees its papers where the equipment is, without a copy and
  without HouseCairn holding a token of Paperless.
- Paperless sends nothing when a document is deleted: its paper stays, with a link that leads
  to nothing, until it is taken away in HouseCairn.
- The papers of Paperless are not on the phone: the protocol is unchanged, and the mobile app
  must learn them (a table of the sync, or a read of `paperless-documents`).
- A task, or its proof, cannot yet be the target: only a piece of equipment and the home.
- The webhook could not be tried against a real Paperless in continuous integration: the tests
  send what the documentation of Paperless says it sends.

# Data model of the synchronization

The mobile app can keep its homes on a HouseCairn server and exchange changes with it
([ADR 0077](../adr/0077-sync-api-for-the-mobile-app.md), cut into lots by
[ADR 0079](../adr/0079-lots-of-the-server-mode-of-the-mobile-app.md)). This page describes
the `sync` application, which keeps the log of those changes. It has no screen; the phone reads
the log through the routes of the [sync API](../api/sync.md) (`sync/api.py`, `sync/reading.py`),
which give the homes of a connection, the changes after a position and the snapshot of a home.

## What is recorded

Every write of a row of a home is a **change**: the row (its entity type and its id), the
fields written with their new values, the clock and the device that wrote them. Changes of
one home are numbered by a **position** (`pos`), 1, 2, 3... with no repeat, and a phone reads
the feed from the last position it has seen. A position has no change only when the view of a
member changed (`changes.view_changed`, below).

| Table | Holds |
| --- | --- |
| `sync_homehead` | One row per home: the last position, the last clock, and the `floor`, the highest position the purge removed. |
| `sync_change` | The feed: position, entity type (`rooms.room`), row id, kind (`put`, `delete`, `restore`), clock, device, fields written. |
| `sync_rowclocks` | One row per row of a home: the clock and device of each field, the fields the server has no column for (`extra`), and when the row was deleted. |
| `sync_memberview` | Per member of a home, the position where what they may read last changed (`since`): a cursor below it has expired. |
| `sync_erasedhome` | The homes that were erased, with the connected apps that were bound to them. Outside the home. |
| `sync_serverdevice` | The device id of the server: one row. |

All but the last two follow the home: erasing a home erases its changes with it.

## Recording a change

Code that writes a row of a home calls `housecairn.sync.changes.record_change` in the
transaction that writes the row:

```python
changes.record_change(home, "rooms.room", room.pk, changes.PUT, {"name": "Hall"})
```

It locks the row of the home until the commit, so the order of the positions is the order of
the commits (SQLite writes one transaction at a time; PostgreSQL waits on the lock). Pass
only the fields whose value changed: a form that sends every field must not give a clock to a
field nobody touched. A deletion is `changes.DELETE`, a restoration `changes.RESTORE`; both
write the field `deleted_at`.

Services do not call it by hand. They write through `housecairn.sync.rows`, which reads the row
as the database holds it, writes, and records the difference, so that only the fields whose
value changed are sent:

| Function | For |
| --- | --- |
| `rows.save(instance, **kwargs)` | `instance.save()`: a new row records every field, an existing one the fields that changed. With `update_fields`, only those fields are compared. |
| `rows.soft_delete(instance)` | A soft deletion of one row, with its tombstone. A row already deleted records nothing. Given a queryset, the same as `rows.soft_delete_queryset`. |
| `rows.soft_delete_queryset(rows)` | A soft deletion of a queryset: one tombstone per row it deleted. |
| `rows.restore(instance)` | `instance.restore()`, with its restoration. A row that is not deleted records nothing. |
| `rows.update_queryset(rows, **values)` | A queryset update with plain values: one change per row and field that changed. |
| `rows.record_created(instances)` | Rows inserted in bulk (restoring an archive). |
| `rows.before(instance)`, then `rows.record_saved(instance, was)` | Read before a write, then recorded after it: the two halves of `rows.save`, for a write it cannot wrap. |

What a row sends is its concrete fields under their column names (`room_id`), without `id`,
`home` (the home keys the change), `created_at`, `updated_at` and `deleted_at`, nor the derived
fields a model lists in `SYNC_DERIVED` (`tasks.occurrence.visible_from`): they are recomputed on
every side and never synced (mobile ADR 0003). Dates are `YYYY-MM-DD`, amounts decimal strings
with the places of their field (`12.50`). An application adjusts that for a model with
`rows.register(model, rows.Spec(...))` in its `ready()`: columns left out (`homes.home` does not
send `required_provider` nor `requires_second_factor`, the sign-in rules of the home), fields without a column (a photo sends its
file as `image`, a reference with the size, type and dimensions of the stored picture, and no
thumbnail; an attachment and a file of a project send theirs as `file`, see `sync.files`), and
fields that read as the clock of their own write (`homes.home.archived_at`: an
archive made on the web is the clock of that write, and an empty value stays empty), and
columns sent but never written by a phone (`read_only`: the unit price of a draw and the plan
an occurrence keeps, [ADR 0092](../adr/0092-the-phone-reads-the-real-cost-the-server-keeps.md)).
A push that sets a `read_only` column is `forbidden`; a value of one the server sets during a
push is recorded as a change of the server after the phone's.

A write made on the web gets a clock from the server's hybrid clock and the device id of the
server. A write that comes from a phone passes its own `stamp` (clock and device id).

## A push

A push (`sync/pushing.py`) applies the operations of a phone through `rows.apply_stamped`, the
writer of the change log for a write that carries its own clock. It records the change first,
which decides field by field which writes win, then writes to the row only the fields that won:
a field whose stored clock is newer is never overwritten, even for a moment. A deletion or a
restoration is the field `deleted_at`, and soft-deletes or restores the row; a link row is
written or removed in its table. Every check that can refuse an operation (role, type, home,
id, references) runs before anything is written; the whole push is one transaction, and an
operation that breaks a rule of the database refuses the push (400) instead of failing.

A `delete` or a `restore` of a row the table does not hold is recorded all the same
(`record_change` alone): its `RowClocks` keeps the clock of `deleted_at`, and `tombstoned_at`
for a deletion, so that a `put` arriving later, from another phone, inserts the row deleted
(`rows._create_stamped`); the snapshot gives such a tombstone as a line of its own. When a push
inserts a row, the columns the phone did not set get the zero clock in `RowClocks`: without a
clock of its own, a field reads as the `updated_at` of the row, the time of the insert, and an
older write of it would lose to nobody. The values of an operation are walked with a stack, not
by recursion (at most 32 levels, texts UTF-8 only), and `extra` is bounded per row (64 fields,
64 KiB), so that a push is refused with 400 rather than failing.

`sync_push` keeps, per connection, the number of each push, the SHA-256 of its body and the
answer, 30 days; the nightly purge removes the older ones. The connection keeps the device id of
its first push (`AppConnection.device_id`).

The guard test runs with the push as the writer too (`tests/test_sync_push_merge.py`): every
entity type is written and deleted by a push, and each write must record its change. The same
file publishes the merge vectors `tests/fixtures/sync_merge.json`, the cases of the per-field
rule applied in every order, for the mobile app to pin.

Once the operations are applied, `sync/repairs.py` runs, in the same transaction, the repair
rules of mobile ADR 0003 and the effects of a closing (ADR 0079, decisions for lot M5b). The
database allows one open occurrence per task, so `rows.apply_stamped` takes a `settle` hook:
an occurrence that would open a second one is written closed for the time of the push, and the
rule decides between them at its end; a new stock movement gets its effect (`delta`), which the
end of the push sets again in the order of the clocks. A repair is written as a change of its
own, with the server's clock, so the phones get it from the feed; an operation whose row a
repair changed is `repaired`. The audit entries and the exits written again after a reverted
undo have ids made from their cause, so that seeing the cause twice writes them once. The
vectors of the rules, `tests/fixtures/sync_repairs.json`, are applied in every order of their
pushes (`tests/test_sync_push_repairs.py`), for the mobile app to pin.

## Clocks and conflicts

A clock is a 64-bit number, `(milliseconds since 1970-01-01 UTC << 16) | counter`, written as 16
lower-case hexadecimal digits. A device id is 16 bytes, written in base64url without padding.
Each field of a row keeps the clock and the device of its last write. A write replaces a field
only if its clock is greater, and for equal clocks if its device id is greater, comparing the
bytes: **the last writer wins, field by field**, so two people who edit two fields of one row
both keep their change. The same stamp twice is a repeat and changes nothing. When every field
of a write loses, no change and no position are recorded, and the result says which stamp won.

The server's clock never goes back when the wall clock does: it is the greater of the last
clock plus one and the wall clock. It is kept per home, under the lock that numbers the
positions. A clock read from a phone is adopted unless it is more than 24 hours ahead of the
wall clock, so that a phone with a wrong date cannot push the others into the future. When the
16-bit counter overflows, it carries into the milliseconds.

A known field that has no clock yet reads as the clock of the row's `updated_at`, with the
device id of the server: rows written before the change log exists are not migrated.

The vectors of `tests/fixtures/sync_clock.json` pin these rules (format, order, the two update
rules, malformed inputs). The mobile app replays the same file, so a change to a rule is a
change to the file in both repositories.

## Fields the server does not know

A field with no column goes to `extra`, a JSON value per row with, for each field, its value,
clock and device. It merges by the same rule and is given back by the feed, so a second phone
gets the field a newer phone wrote. When a later version gains the column, its migration
moves the value out of `extra`.

## What each member reads

A read-only member is given the reports they made and no others, by the rule of the site
(`reports.services.visible_among`, read by `sync.visibility`): the feed leaves the changes of the
other reports out in its query, the snapshot their rows and tombstones, and `GET` of a file the
photo of one (`404`). The view is read after the head, in the same transaction for the snapshot.

When an owner makes a member read-only or a member again, or when a person joins the home again
by an invitation, `changes.view_changed` moves the head on by one position with no change and
writes that position to `sync_memberview`. A cursor below it is answered `410`
`cursor_expired`, and the phone starts again from the snapshot of its new view (ADR 0086).

## Erased homes

Erasing a home writes one row to `sync_erasedhome` in the same transaction, with the ids of the
connected apps bound to the home. That row, not the home, tells a phone that the home is gone.
It is kept: it is a few dozen bytes, and the 400 days of retention below do not apply to it.

Restoring an archive (as a copy or not) records the new home and every row it inserts, whatever
their application, with every field: a phone that reads the feed from position 0 gets them all.
An archive whose `updated_at` of the home or of a row is more than 24 hours ahead of the clock of
the instance is refused: a field with no clock of its own reads as that date, and a date in the
future would hold the clock of the home there.

## Retention

A change, a deleted row and its tombstone are kept 400 days; a task of the worker removes
them every night at 03:30 (time zone of the instance). The purge removes the changes created
more than 400 days ago (exactly 400 days old is kept), records in `floor` the highest position
it removed, so that a cursor below it can be answered with 410, and removes the clocks of the
rows deleted more than 400 days ago, with those rows when they are still deleted. What hangs off
a purged row goes with it: the items and photos of a purged room lose their clocks too, and the
files of their photos are removed from the disk once the purge is committed. A row that stays but
whose reference the purge empties (`SET_NULL`: the paint of a room whose article is purged, the
contract of an item whose contractor is) records that change, as any write of a row does.

The rows a purged row takes with it by cascade (the quotes of a project, the rows of its link
tables) lose their clocks too, and their files are removed from the disk once the purge is
committed: the purge leaves no clock without its row and no file without its record.

## Which applications record their changes

An application is covered when every write path of its models calls the change log and the
guard test below lists it in `COVERED_APPS`. The applications are covered one lot after the
other ([ADR 0079](../adr/0079-lots-of-the-server-mode-of-the-mobile-app.md)); each has its
own section here.

### Stock and reports

`stock` records `stock.article`, `stock.supplier`, `stock.movement` and the link rows
`stock.article_rooms` and `stock.article_compatible_items`; `reports` records `reports.report`.

They write through `housecairn.sync.rows`, the one helper of the change log, which turns a
write into a change:

- `read` takes the state of a row before the write and `record_save` records the fields whose
  value differs afterwards, read again from the database (a new row is a `put` of every field,
  a form that sends every field records the ones that changed and no other);
- `soft_delete` and `soft_delete_all` write the deletion of one row or of a queryset, a tombstone
  per row; `update_rows` is a queryset `update` that reads its rows once, then records them one
  by one;
- `set_links` writes a set of links (the rooms and the compatible items of an article). Each
  element is a row of a link table whose id is `uuid5(home, "<entity>:<owner id>:<other id>")`:
  adding one is a `put` of `<owner>_id` and `<other>_id` (a `restore` when it was removed before),
  removing one is a `delete`.

What the two applications send is registered in `stock.syncing` and `reports.syncing`: their
`created_at`, and a file by the name of the stored file.

Values are those of the protocol: decimals as strings, dates `YYYY-MM-DD`, instants as clock
strings, foreign keys by their column name (`article_id`). A movement does not carry its effect
(`delta`), which is derived on read. A file field holds the name of the stored file, and the
columns derived from a file (its type, its size, its thumbnail) are not fields: the feed gives
it as a file reference named by the id of its row, and a reference a phone pushes is kept in
`extra`, until a lot maps them as lot M6 did for the photos, the attachments and the files of
a project ([Sync API, Files](../api/sync.md#files)).

A row that goes for good (the retention purge, the erasure of a home, the deletion of an account)
leaves nothing behind: `stock.cascades` and `reports.cascades` remove the clocks of the children
that have no foreign key to their row (suppliers, movements, link rows) and the files on the
disk, and record the reference that a report or a movement loses (`SET_NULL`) as a change.

## Deterministic ids

The rows that have a uniqueness rule get the ids of mobile ADR 0003, so that the web and a
phone that make the same row make it under one id, whose fields then merge
([ADR 0077](../adr/0077-sync-api-for-the-mobile-app.md), need 2). `housecairn.sync.ids` computes
them: a UUID version 5 in the namespace of the home, from a name in UTF-8, ids in their
lower-case canonical text, the year in four decimal digits.

| Row | Name | Written by |
| --- | --- | --- |
| successor of an occurrence | `next:<occurrence>` | `tasks.services._spawn_next` |
| material line of a task | `material:<task>:<article>` | `tasks.materials.add_material` |
| draw of a material | `draw:<occurrence>:<article>` | `tasks.materials.draw_for_done` |
| annual envelope | `envelope:<year>` | `projects.services.set_envelope` |
| row of a link table | `<entity type>:<owner>:<other>` | the change log of the link |

Because the id names the row, a row of that id may exist already: an undo deletes the successor
and the draws of a closing, and removing a material deletes its line. `sync.rows.create_or_revive`
then brings the row back from its tombstone (a `restore`, then a `put` of the fields that
changed) instead of inserting a second one. A restore as a copy, which gives every row a new id
([ADR 0069](../adr/0069-restore-as-a-copy-with-new-identifiers.md)), names these rows again from
the new ids of their parents, the chain of successors from its start.

The rows written before these ids keep their random id: none was ever sent to a phone, and a
phone reads them from the snapshot before it writes, so nothing is migrated.
`tests/fixtures/sync_ids.json` holds vectors of every row of the table in two homes (the home,
the inputs, the exact name and the id), which the mobile repository pins as it does the
recurrence vectors; `tests/test_sync_ids.py` replays them against an RFC 4122 version 5 written
out by hand and against the rows the web writes.

## The guard test

`tests/test_sync_guard.py` lists the models of the homes and fails when a write of a model of a
covered application adds no change. A lot that covers an application adds its name to
`COVERED_APPS` and, for each model, one scenario per kind of write (save, queryset update, soft
deletion, hard deletion) that runs the code the application really runs, in a file of its own,
`tests/sync_scenarios_<lot>.py`, that the test loads. A kind that cannot happen goes to
`NOT_APPLICABLE` with its reason. An application that is listed without scenarios, or whose
scenario writes without recording, fails. Covered today: `homes` (the home itself) and `rooms` (rooms, items, photos); the later lots add their application to the table below.

## Covered applications

| Application | Lot | Rows |
| --- | --- | --- |
| `projects` | M3e | project, budget line, quote, file, link, task of a project, annual envelope, rooms of a project |
| `tasks` | M3c | contractor, task, task material, occurrence, material draw, attachment |

**Projects.** The services of `housecairn.projects` call `housecairn.projects.changelog`, which
compares the row with what the database held before the write and records the fields whose
value changed. A change carries the columns of the model, a foreign key by its column name
(`project_id`); it leaves out the times the server keeps, where the reading of a link's page
stands (`preview_state`, not data of the home, as in the export) and the stored files of a
`projects.projectfile`, whose references the lot of the files maps. Taking a task out of a
project deletes its link for good, so that the task may join another project, and leaves a
tombstone first; so does deleting a project for the links to its tasks.

**Link tables.** A row of a link table has no id a phone could share: its change is recorded
under `uuid5(home, t + ":" + owner + ":" + other)`, as ADR 0077 names it
(`housecairn.sync.rows.link_row_id`). Linking two rows again restores the row from its tombstone.

**Restore.** A restore records the rows it inserts itself (`sync.rows.record_created`), the rows
of the projects included; the rows of a link table have no row of their own there. The projects
section of the export therefore gives `on_written`, which a restore, as a copy or not, calls with
the rows of the section once they and their links are written, in its transaction: the
application records the links under their new ids.

**Tasks.** Taking back a closing deletes the occurrence that followed with a tombstone instead
of erasing it, and lets go of the occurrence it followed, so that the closing can be made again.
An attachment sends its file as `file`, a reference with its size, type and dimensions, as a
photo does. Deleting an account takes it off the tasks it is assigned and the occurrences it
closed, with a change for each, where the database would empty them without one.

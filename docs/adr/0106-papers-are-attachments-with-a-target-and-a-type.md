# 0106. Papers are attachments with a target and a type

- Status: accepted. The choice of widening `Attachment` rather than adding a model was the
  maintainer's, before the work started.
- Date: 2026-12-26
- Completes: [0034](0034-task-attachments.md) (photos and files of tasks) and
  [0093](0093-an-archive-of-before-takes-the-values-of-the-migrations.md) (the table of fields
  an archive of before may lack)

## Context

A piece of equipment is only useful with its papers: the invoice, the manual, the warranty. A
yearly task is only worth something with the proof that it was done: the sweep certificate, the
receipt of the servicing. Both are files, and the application already stored files of a task
with their content check, size limit, thumbnail, erasure (ADR 0036), export (ADR 0048) and
sync (ADR 0077, 0085). A second model for papers would have doubled each of these.

## Decision

**A paper is an `Attachment`.** The table gains three columns and two rules; nothing else about
files changes. The new `papers` route serves the same files through the same response
(`files.attachment_response`) and under the same rights as `attachments`.

- **Target.** `task` becomes optional and `item` is added. A paper is of one task (and, as its
  proof, of one of its occurrences), or of one piece of equipment, or of neither, which is the
  home. A paper never has both a task and an item, and an occurrence needs its task; the
  database checks both (`attachment_task_or_item`, `attachment_occurrence_has_task`).
- **Type.** `kind`: `invoice`, `manual`, `warranty`, `proof`, `other`, or empty when nobody
  said. A file joined to a time of a task from its details page starts as `proof`. The type is
  a label: it changes nothing about what the file may be.
- **Paperless reference.** `paperless_id`, optional and read by nothing yet, as on the quotes
  of a project: room for the connector, so that it needs no migration of the
  papers.
- **Limit.** 30 papers per task, per piece of equipment and for the home itself, the limit
  ADR 0034 gave to a task.
- **Where they show.** On the sheet of a piece of equipment, a **Papers** block after its
  photos and before its history. On the details page of a time that is done, **Attach a
  proof**, folded and never required. On the history of a task, a line **Proof:** under the
  time it belongs to. A block with nothing in it is not shown to a member who may only read.
  The papers of the home have no screen yet: the sheet of the home will show them.
- **Rights and isolation.** Unchanged and tested for every target: reading is for the members
  of the home, writing for members and managers, a paper of another home is a 404, an item
  of another home is refused.
- **The way out.** The files of a piece of equipment are erased with it, and with the room that
  holds it (`rooms.services` calls `tasks.services.erase_papers_of_items`, once the deletion
  is committed, as for a task). The export holds the new columns, and only the papers whose
  task and piece of equipment are still there (a file of a task or an item deleted from a
  phone stays on the disk, and is not exported, so it never comes back as a paper of the
  home); the columns are optional in the published schema and take their empty value for an archive of before
  (`homes.archive_versions.ADDED`). The sync rows carry them as fields; a phone that does not
  know them ignores them (protocol section 4).

## Consequences

- No new screen to learn: the papers sit where the thing they belong to is.
- A file kept with a task is now also a paper: its type may be set at upload.
- **API v1 keeps its contract.** `attachments` stays what it was, the files of tasks (`task`
  never null), and gains `kind`, optional. The papers whole are a new route, `papers`, with
  `item` and a `task` that may be null; an upload with neither is a paper of the home. Making
  `task` nullable in `attachments` would have broken a client that reads it as always set (the
  contract check of ADR 0096 says so).
- Only the web erases the files of equipment it deletes. An item deleted by a phone leaves
  its papers on the disk until the home is deleted (checked: the sync deletes the row only);
  erasing them when such a deletion is applied is for a later sync lot.

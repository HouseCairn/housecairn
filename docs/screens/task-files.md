# Papers: photos and files of a task, of an item, of a time done

A paper is a photo or a file kept with something: a task, a piece of equipment, or one
time a task was done, as its proof. The papers of a task are shown on its [page](task.md).
**Add photos or files** opens `/h/<home id>/tasks/<task id>/attachments/new/`, where several
files can be chosen at once; from a phone, the chooser offers the camera. Files can
also be joined when the task is added.

**Type.** Each paper may say what it is: **Invoice**, **Manual**, **Warranty**, **Proof** or
**Other**; the form does not require it, and a file of which nobody said has no label. The
type changes nothing about what the file may be.

**Equipment.** On the [item](item.md) sheet, **Add a paper** opens
`/h/<home id>/items/<item id>/papers/new/`, the same form. The papers are listed under
**Papers**, each with its type, its date and its size. Deleting the item, or the room that holds
it, erases its papers and their files.

**Proof of a time done.** The details of a time that is done (**Details** under a task
[in its history](task.md)) end with **Attach a proof**, folded: it opens at
`/h/<home id>/tasks/<task id>/occurrences/<occurrence id>/proof/new/`, with the type set to
Proof. The proof is shown under that time in the history of the task, as **Proof: <name>**.
Nothing makes a proof compulsory.

**The home.** A paper of the home itself (neither a task nor an item): a diagnostic report, a
deed, an insurance policy. The [page of the home](home.md) lists them under
**Papers**, and **Add a paper** there opens `/h/<home id>/papers/new/`, the same form. A
person who may only read sees the list, and nothing when there is none.

| Kind | Accepted |
| --- | --- |
| Images | JPEG, PNG and WebP, treated like the [photos of a room](photo-form.md): the location and the other information stored in the file are removed, a large image is reduced, a thumbnail is made. |
| Documents | PDF, plain text (UTF-8), Word (`.docx`), Excel (`.xlsx`) and OpenDocument text and spreadsheet (`.odt`, `.ods`). |

HouseCairn checks the content of each file, not its name or the type your browser
announces: anything else is refused with the file named. Documents are stored as
they are and only ever sent back as a download, so a document cannot run in your
browser. The default limit is 10 MB per file, the one of
`HOUSECAIRN_PHOTO_MAX_BYTES` (see [Rooms and items](../guides/rooms-and-items.md)),
and a task, a piece of equipment and the home each hold 30 papers at most. The name you see is the name of the file, cleaned
of any folder and special character.

A file opens at `/h/<home id>/task-files/<file id>/` for the members of the home
only. **Delete** next to a file removes it from the screens and the API and erases the
file from the disk; deleting the task does the same for all its files. The files are
part of the [export of the home](../administration/data.md) and go with the home
when it is deleted. A voice note cannot be recorded yet.

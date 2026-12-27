# Import tables

Adds rows to a home from CSV files: rooms, items, tasks, stock and contractors. Managers and
members open it from the page of the [home](home.md), at the end of **Tables for a spreadsheet**;
people who only read do not see it.

Give one file per table, as many as you like. A file has the columns of the table that the home
exports under the same name: export it, fill it in a spreadsheet, import it. Only the column that
names a row is required (`name`, or `title` for tasks). Files are comma-separated UTF-8, and at
most 1,000 rows and 2 MB in all. A file past a limit is refused whole, with the reason. Excel and
LibreOffice need a few settings to keep commas, dates and accents ([Export and
deletion](../administration/data.md)).

- **Preview** checks every row and writes nothing. For each table it shows the rows accepted and
  refused, each refused row with its line and the reason.
- **Import** adds every row at once. While one row is refused, the button is not offered: correct
  the file and choose it again. A warning (a name already used, a person left unassigned) does not
  stop the import. It is all or nothing, and it is recorded in the [activity log](audit.md).
- **Cancel** leaves without adding anything. The preview can be confirmed for 30 minutes; after
  that, give the files again.

A row whose `id` already exists in this home is refused; a row with no `id` is added at each import, so importing the same file twice adds those rows twice. A room, item or contractor named in a row is the
`id` or the exact name of a row of this home or of the same import. The person assigned to a task
is the display name of a member; if no single member has it, the task is left unassigned. Dates
are written `YYYY-MM-DD`. Photos and files are not in the tables.

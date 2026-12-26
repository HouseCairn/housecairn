# Contractor

The sheet of a contractor, at `/h/<home id>/contractors/<contractor id>/`: name, trade,
phone, email address, address, note, the verdict (**Call again** or **Avoid**, when it has one),
the **Last price** and the tasks that name them. The last price is the amount typed on the latest
done time of a task of the contractor that has one, with its date and the task; nothing is shown
until there is one. Neither the note nor the verdict is in the contact file.

- **Download the contact (.vcf)** gives a contact file (vCard 3.0, `text/vcard`) that
  iOS, Android, Outlook and Thunderbird import as a new contact. Every member of the home
  can download it, view-only members included. The file name is the contractor's name
  without accents or punctuation, and everything typed in the sheet is escaped, so a note
  cannot add a field to the file.
- **Edit** is the one button of the page and **Delete** is in the **More actions** fold, with
  **Download the contact (.vcf)**; both are for those who can write in the home (the file is
  for everyone who can read it, outside the example home). Under the title, the verdict is a
  label. A contractor with no task shows no empty block. Deleting a contractor
  keeps the tasks that named them, without a contractor, and the maintenance contracts of
  the items that named them, without a provider: the number and the link of the contract stay.

The phone number and the email address are links (`tel:` and `mailto:`).

# Quote form

Adds a quote to a [project](project.md) or changes one. Managers and Members only.

- **Contractor**: pick a contractor of the home from the suggestions, or type a new name, which joins
  the [contractors](contractors.md) when you save. Empty means nobody.
- **Amount** is in the currency of the home, from 0 to 9999999999.99
  ([how to type one](../guides/amounts.md)).
- **Date** and **Valid until** are optional; the validity cannot end before the date.
- **Status** is requested, received, accepted or rejected. An accepted quote is **committed on** a
  budget line of the project, which you choose; with any other status the line stays empty.
- **File of the quote** takes an image, or a PDF, text, Word, Excel or OpenDocument file, up to 5 files
  for a quote. **Delete** removes one.
- **Document in Paperless-ngx** notes the number of the document and its link; the project shows the
  link with the quote.

**Delete the quote** asks for confirmation and releases what it committed. **Cancel** and the form
once sent lead back to the screen it was opened from, usually the project.

A step of the [guide](guide-scenario.md) can open this form filled in with an example.

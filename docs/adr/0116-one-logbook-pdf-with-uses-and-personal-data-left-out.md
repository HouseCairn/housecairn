# 0116. One logbook PDF, with its uses, and what is personal left out

- Status: accepted
- Date: 2026-12-26
- Builds on: [0047](0047-qr-labels.md) (a PDF made on the server with ReportLab),
  [0084](0084-interactive-guide-and-example-home.md) (the example home never leaves),
  [0089](0089-an-archived-home-is-read-only.md) (an archived home is read only),
  [0106](0106-papers-are-attachments-with-a-target-and-a-type.md) (papers),
  [0109](0109-the-sheet-of-the-home-its-details-its-suggestions-and-its-diagnostics.md) (the sheet
  of the home and its diagnostics),
  [0111](0111-reception-of-the-works-and-projects-to-start-from.md) (the reception of the works)

## Context

A home's history was on screen and in an export meant for a machine (ADR 0048), not in a document
a person hands over: the folder given to a buyer, the inventory an insurer asks for after a
claim, what a tenant or a sitter should know, the summary of a year. Each of these is the same
reading of the same home with different blocks, and each goes to someone outside the household,
so what it says about people and money matters more than its layout.

## Decision

**One generator, several uses.** A new app `logbook`, with no model and no migration, reads the
home through the querysets of the other apps and returns one PDF. The use chooses the blocks and
their order (`logbook.usages.BLOCKS`): **Sale** (the home, diagnostics, works received, equipment,
upkeep done, papers), **Insurance** (the home, equipment, invoices and warranties, photos),
**Tenant** (the home, where to cut the water, gas and power, contractors, diagnostics, equipment,
manuals), **Year in review** (a chosen year: counts, upkeep done, works, diagnostics),
**Emergency sheet** (where to cut, notes, contractors, the home) and **Claim file** (the
deadline, what is concerned, equipment, photos, papers, upkeep done). A block with nothing in it
is left out. Making the text (`content.build`) and setting it (`pdf.render`) are apart, so that
what the PDF says is tested without reading a PDF.

**What is personal is left out unless asked.** One box, unticked by default: *Include names,
contacts, amounts, notes and photos*. Unticked, the PDF holds no name of a person or a
contractor, no phone, e-mail or address, no price or cost, no serial or contract number, no free
note (the emergency notes included, which may hold an alarm code), no name of a paper (its type
only), no photo, and not the name of the home, which is often an address; its last line says
what was left out. Titles of tasks, names of rooms and items stay: they are what the document is
about. One box rather than one per kind of data: a person who hands a file over decides once,
and the default is the one that is safe with a stranger.

**Where it starts, with no new menu.** **Logbook (PDF)** is a row under **Settings** on the page of
the home, beside the QR labels and the reports; **Prepare a claim file** is a button on the page of
a room and of an item, beside **Report a problem**. The page `/h/<home id>/logbook/` lists the
uses, then shows the form of one (`?usage=`); the **+** sheet keeps its five entries
(ADR 0104).

**Who.** Every member, a view-only member included: the PDF holds only what they can already
read on screen. A stranger gets a 404, a room or an item of another home in the address a 404,
signed out goes to sign in. An archived home still makes one (reading, ADR 0089). The example
home of the guide has none: a PDF is a way out of the instance (ADR 0084). Each PDF made is an
entry `home.logbook` of the activity log, with its use and `personal` or `masked`. The API has
the same PDF (`POST /api/v1/homes/<id>/logbook/`, ADR 0003), with the same rules; a token needs
`write`, as for printing labels.

**Bounds.** A block lists its 200 most recent rows and says how many more there are; 24 photos at
most, taken from the thumbnails the application already made (never the original), each at most
2 MB and 4096 pixels a side, written again as a plain JPEG; a cell holds 200 characters, a note
500. With these bounds a home of 400 items and 2,000 times done is made in a few seconds and
under 2 MB, in the request, without a background job.

**Text that cannot act.** Every text is plain text until the PDF: control characters are taken
out, line breaks become spaces, and the text is escaped before ReportLab reads its paragraph
markup, so a name typed as `<img src=…>`, `<a href=…>` or `<font>` is printed as typed and loads,
links and changes nothing. The file carries no link, no script, no form; its title is that of the
use, never a text typed by someone.

**A font that writes French, embedded.** Bitstream Vera, the font that ships inside ReportLab
itself (its licence allows redistribution), regular and bold, embedded as a subset: accents,
*œ*, *€* and French quotes show in every reader. No new dependency, nothing fetched. A character
the font does not have is printed as `?`.

**French rules, said as French.** The claim file starts with the deadline to declare the damage
to the insurer, as Service-Public states it, read on 2026-12-26: 5 working days from finding a
water damage ([F1352](https://www.service-public.gouv.fr/particuliers/vosdroits/F1352)), 5 working
days for a fire or an explosion
([F21532](https://www.service-public.gouv.fr/particuliers/vosdroits/F21532)), 2 working days for a
theft ([F2028](https://www.service-public.gouv.fr/particuliers/vosdroits/F2028)), 30 days from the
decree in the *Journal officiel* for a natural disaster
([F3076](https://www.service-public.gouv.fr/particuliers/vosdroits/F3076)), each "or the longer
time of the contract"; *other* refers to the contract. No date is computed: working days leave
out public holidays, and the day the damage was found is the person's. The sale, insurance,
tenant and year PDFs end by saying that, in France, they do not replace the *carnet d'information
du logement* that article L126-35-2 of the construction code asks for after a construction or
works with an effect on the energy performance
([F36759](https://www.service-public.gouv.fr/particuliers/vosdroits/F36759)). These texts are to
be read again by a lawyer before they are relied on; they are dated here so that a change of the
rule can be traced.

## Consequences

- The phone does not make the PDF yet. The mobile app has its own PDF package; making the same
  logbook there, and the emergency sheet offline, is a later change of the mobile app, which
  should follow these uses, their blocks and the box left unticked; until then, a phone in server
  mode can ask the API for the PDF. Nothing of the sync protocol changes here.
- The PDF holds the list of papers, not the papers themselves: one file stays small and safe,
  and the papers are downloaded from their pages or in the export.
- A suggestion of what to include per use (the prices for an insurer, the contacts for a sitter)
  is left to the person: the box is the same for every use.
- No archive to import in another instance (the transfer to a buyer): the export exists
  (ADR 0048), and a filtered one is a later decision.

## Alternatives

- **One page per use, each with its own code**: six generators that drift apart. Rejected for one
  reader and a table of blocks.
- **A box per kind of personal data**: more choices on a form shown rarely, and a default that is
  easy to get wrong. Rejected for one box, unticked.
- **HTML printed by the browser**: the layout would depend on the browser and on its print
  settings, and the phone could not make the same file. Rejected; ReportLab is already a
  dependency (ADR 0047).
- **Helvetica, as the labels use**: it is not embedded, so each reader draws it with a font of
  its own, and it covers Windows Latin-1 only. A label holds a name; a logbook holds pages of
  text typed by people and is printed by others. Rejected for an embedded font.
- **A background job**: not needed within the bounds above; it would add a page to wait on.

# Logbook (PDF)

The logbook of a home as one PDF file to hand over, at `/h/<home id>/logbook/`, opened by
**Logbook (PDF)** under **Settings** on the [page of the home](home.md), or by **Prepare a claim
file** on the page of a [room](room.md) or an [item](item.md). Every member makes one, view-only
members included: it holds only what they can already read. The example home of the guide has
none ([ADR 0084](../adr/0084-interactive-guide-and-example-home.md)).

The page lists the uses. Choosing one opens its form, with **Make the PDF**, which downloads
`housecairn-<use>.pdf`. The file is made on the server, in the language of the page, on A4 paper;
it carries no link and nothing is fetched to make it.

| Use | What the PDF holds, in this order |
| --- | --- |
| Sale | The home, the diagnostics, the works received with the end of their ten-year warranty, the equipment, the upkeep done, the papers. |
| Insurance | The home, the equipment with its purchase date, the invoices, warranties and proofs, and, when you include them, the serial numbers, the prices with their total, and the photos of the equipment. |
| Tenant | The home, where to cut the water, the gas and the power, the contractors (when you include them), the diagnostics, the equipment, its manuals. |
| Year in review | For the **Year** chosen: what was done and skipped, the real cost (when you include it), the upkeep done, the works received, the diagnostics made. |
| Emergency sheet | Where to cut the water, the gas and the power, then, when you include them, the emergency notes and the contractors with their phone; then the home. |
| Claim file | See [below](#claim-file). |

A block with nothing in it is left out, and a block lists its 200 most recent rows, then says how
many more there are; a claim file or an insurance inventory holds 24 photos at most. Items that
were retired are left out, except the one a claim file is about. In France, the logbook does not
replace the *carnet d'information du logement* (CIL) that the law asks for after some works; the
sale, insurance, tenant and year PDFs say so at their end.

## What is personal

**Include names, contacts, amounts, notes and photos** is not ticked. Unticked, the PDF holds no
name of a person or a contractor, no phone, e-mail or address, no price or cost, no serial or
contract number, no note (the emergency notes included), no name of a paper (only its type), no
photo, and not the name of the home; its last line says so. Tick it to give them, for an insurer
or a person you trust.

Every logbook made is an entry `home.logbook` of the [activity log](audit.md), with its use and
whether the box was ticked.

## Claim file

From a room, the file is about that room and its equipment; from an item, about that item alone;
from the page of the home, about the whole home. **What happened** sets the deadline written at
its top, as Service-Public states it for France:

| What happened | Deadline written at the top |
| --- | --- |
| Water damage | 5 working days from finding it, or the longer time of the contract |
| Fire or explosion | 5 working days, or the longer time of the contract |
| Theft or break-in | 2 working days from finding it, with a complaint |
| Natural disaster | 30 days from the decree in the *Journal officiel* |
| Other damage | The time of the contract |

Then come what is concerned, the equipment, its photos (when you include them), its papers and
the upkeep done there.

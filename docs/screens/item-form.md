# Add or edit an item

The form to add an item to a room, at
`/h/<home id>/rooms/<room id>/items/new/` (from the page of a room) or
`/h/<home id>/items/new/` (from the [Equipment](equipment.md) list, with `?room=<room id>`
to preselect the room), and to edit one, at
`/h/<home id>/items/<item id>/edit/`.

| Field | Content |
| --- | --- |
| Room | The room the item is in. Choose another one to move the item; its photos go with it. |
| Name | Required, 120 characters at most. |
| Type | Equipment or surface. |
| Brand | Free text, 120 characters at most. The brands already entered for the items of the home are suggested as you type; any other text is kept. |
| Model, serial number | Free text, 120 characters at most each. |
| Purchased on, price, purchased at | Folded under **Purchase**. The date; the price, in the currency of the home, not negative, two decimals at most; the shop or the place, 120 characters at most. The sheet adds the price to the real cost of the tasks. |
| Installed on | A date. |
| Manufacturer's warranty | Apart from the maintenance contract. **Duration**: a number from 1 to 99, in months or years (years when nothing is chosen). **Given by**: the manufacturer or the shop, and its name. **Starts on**: empty, from the purchase date. **Ends on** is worked out from the start and the duration when both are known, and shown under the fields; type it only when you do not know them. |
| Maintenance contract: provider | Who services it: one of the contractors of the home, or the last choice, **Add a contractor…**, which shows the fields of a new one right under the list: its name (required) and its trade. The contractor is created when the item is saved; complete it later on its [sheet](contractor.md). A form refused for another reason creates no contractor, and a name that is already a contractor of the home, whatever its case, is refused: choose it in the list. Without script the fields of a new contractor are always shown, and read only when **Add a contractor…** is chosen. Optional. |
| Maintenance contract: number | The number to quote when you call them, 120 characters at most. |
| Contract link | An `http` or `https` address. |
| Links | One address per line, then an optional label; ten at most, `http` or `https` only. |
| Notes | Free text, 4,000 characters at most. |
| Retired on | Folded under **End of life**. The day the item stopped being used; it then leaves the lists, and its sheet and history stay. Take the date off to bring it back. To replace it by another item in one go, use **Replace** on its [sheet](item.md). |

Only the name is required. The purchase, the manufacturer's warranty, the maintenance contract,
the end of life, and the links and notes are folded under their title, as the optional parts of the
[task form](task-form.md) are; a part opens by itself when one of its fields has a value or
an error.

The link at the top and the form once sent lead back to the screen the form was
opened from: an item added from its room goes back to the room, with the message
**Item added · Open**. Saved changes go back to where the form was opened.

## Saved as you go

When you edit a record that exists, each field is saved as soon as you change it, or after a short pause in typing, and **Saved** shows under the button (a screen reader announces it). An error shows under its field, and what you typed stays. A contractor, room, item or stock item added in place, and a file, wait for **Save**; so does every change without script.

## Opened from the guide

A step of the [guide](guide-scenario.md) opens this form in the example home, filled in from its
address by **Fill in for me** with the values of the example (the room, the name and the type of the coffee machine, then its brand and model). The form shows them and
saves nothing until you press its button; each value is checked by its field first, and one the
field refuses (a choice that does not exist, a room of another home, a text too long) is left out, as if you had
not typed it. Saved, the form comes back to the guide.

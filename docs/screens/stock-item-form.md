# Add or edit a stock item

The form to add a stock item to the [stock](stock.md) or to edit one. Managers and Members only. Only
the **Name** is required.

| Field | Content |
| --- | --- |
| Name | Required, 120 characters at most. |
| Manufacturer reference, dimensions | Free text, 120 characters at most each. |
| Storage location | Where it is kept, for example "garage, second shelf". |
| Unit, Which unit | A unit of the list (piece, litre, metre, kilogram, roll, box...) or **Other**. |
| Threshold | The stock item is flagged when the stock falls to this quantity or below. |
| Unit price | What one unit costs, in the currency of the home; optional. Tasks that list it are planned from it ([budget](../guides/budget.md#the-stock-in-the-cost-of-a-task)). |
| Rooms | The rooms where it is used, besides those of the equipment it fits. |
| Compatible items | The equipment of the home it fits. |
| Photo of the label | JPEG, PNG or WebP, 10 MB at most by default, kept without its location (see [Photos](photo-form.md)). |
| Notes | Free text, 4,000 characters at most. |

The quantity is not a field: the stock starts at zero and changes with the movements, recorded on the
[stock item](stock-item.md). When editing, each field is saved as you change it and **Saved** shows
under the button; the photo waits for **Save**.

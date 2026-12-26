# Replace an item

The form that replaces an item by a new one, at `/h/<home id>/items/<item id>/replace/`,
opened by **Replace** on the [sheet of the item](item.md). Members and managers only; an item
already retired cannot be replaced again.

| Field | Content |
| --- | --- |
| New item | Required, 120 characters at most. |
| Brand, model | Free text, 120 characters at most each. The brands already entered are suggested. |
| Purchased on | The date the new item was bought. |
| Old item retired on | The day the old item stops being used; today when empty. |

**Replace** makes the new item in the same room and of the same type, moves to it the tasks of
the old item that still have something to do, retires the old item and links the two, then opens
the sheet of the new item. What was done on the old item stays on its sheet and shows in the
history of the new one. Its photos, its stock items and its QR label stay with the old item.

Price, place of purchase and warranty of the new item are filled in on its
[form](item-form.md).

# Stock and supplies

The spare parts and supplies of the house: the filter of the ventilation unit, the tin of paint of
the living room, the batteries of the smoke detectors. Every field is optional except the name.

## Add a stock item

Open **Stock** in the navigation, then **Add a stock item** (or tap **+** and choose **Something to
restock**). Give it a name and, if you have them at hand, the manufacturer reference, the
dimensions, the unit and where it is kept. A photo of the label saves typing the reference.
HouseCairn keeps the picture and nothing else: the location and other hidden information are
removed.

The **unit** comes from a list (unit, litre, millilitre, metre, kilogram, roll, box) plus **Other**,
where you write your own (bag, pallet). Quantities are written with it: *1 litre*, *250 mL*. There
is no conversion between units.

Choose the **compatible items** when the part fits a given piece of equipment (the boiler a filter
fits), and the **rooms** where it is used. Type in the field to narrow the list, pick one, and it
becomes a chip you can remove. The page of a room lists the stock items that concern it: listed on
the room, compatible with one of its items, or its paint left over.

You can also start from the equipment: its **Stock items** section links others (**Link a stock
item**), adds a new one (**New stock item**) and takes a link away (**Remove**, which keeps the
stock item).

## Scan a barcode

Type the 8 to 14 digits of the **barcode (EAN)**, or press **Scan** to read them with the camera. A
code read wrong is refused. If the administrator turned on the [barcode
lookup](../administration/barcodes.md), a scanned code shows what open databases know of the
product. **Use these values** fills only the empty fields; nothing is saved until you save the form.
**Keep this photo** uses the photo as the label of a stock item that has none.

## Count what you have

The quantity is never typed in: it is the sum of the movements. On the page of an item, enter a
quantity and press **Add to stock** after a purchase, **Take from stock** when you use some, or
**Count what's left** after counting the shelf, which corrects the stock to what you counted. A
movement is never edited: a mistake is corrected by another one, so the history always explains the
figure. A count sets what is on the shelf now, whatever its date; the date only places the line in
the history.

Set a **threshold** to see which items are running out. They carry a **To buy** label and go to the
top of the **Stock** screen.

## Know what to buy

The **Stock** screen opens on **To buy**: the items at or below their threshold, then those a task
due in the next 30 days needs more of than you have, each with its reason. At the shop, press
**Bought** with the quantity (the one proposed is a start): it goes into the stock and the item
leaves the list. **Undo** in the banner takes it back. **Share the list** gives it as text to copy
and send.

**Something to restock** adds an item by its name, and so does **Add to To buy** on the page of an
item or the **+** of its row in **All stock**. A name that does not exist makes a stock item, so a
task can use it later. It is a list of the stock, not a shopping list: no free text, no aisle, no
price. When a task due within the week lacks stock, [To do](../screens/today.md) says so above the
tasks.

## Let the tasks use the stock

**Done** on a task takes the quantities listed in its **What you need** from the stock, and **Undo**
puts them back (see [Tasks and repeating](tasks-and-recurrence.md)). The page of the stock item
names the task on each movement.

## Give an item a unit price

An item can have a **unit price**: what one unit costs, in the currency of the home. It is optional
and never negative. It is not what you paid last time. It is the price HouseCairn uses to plan the
cost of the tasks that use the item ([Budget](budget.md#the-stock-in-the-cost-of-a-task)).

When an item has no unit price and you give a supplier a last price paid, that price becomes the
unit price, once. Correct it in the form of the item if it is not the one you want. A unit price
already there is never replaced. An item added from the form of a task has no price until you give
it one on its own page. It is linked to the equipment of that task, if the task has one.

## Note where to buy

Add suppliers to an item: name, their reference, the purchase link and the last price paid. The link
is only a link: HouseCairn makes no request to it. The search also finds an item by the name of a
supplier.

## Share

Everyone in the home sees the same stock. Members and Managers change it; View only members change
nothing. The stock, the materials of the tasks and what each closing took are part of the [export of
the home](../administration/data.md), label photos included, and are erased with it.

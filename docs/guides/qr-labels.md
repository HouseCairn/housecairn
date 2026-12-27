# QR labels and reports

Stick a label on the boiler: scanning it opens its page. Anyone in the household can report a
problem in two taps.

## Print stickers

Open **QR labels** on the home page, tick the rooms, items and stock items to label, choose a layout
and press **Print the labels**. You get a PDF: an A4 sheet of 3 by 8 labels (63.5 by 33.9 mm, the
format of common adhesive sheets), or a 62 mm roll with one label per page for a label printer of
the Brother QL kind. Print at 100 %: no scaling, no "fit to page". Each label has the QR code, the
name of the object and where it is (the room of an item, the storage place of a stock item).

The code holds the address of the server and a random identifier, nothing else: no name, no room.
Ask the administrator to set the public address of the server **before printing**. If the server
later moves to another address, the stickers already stuck stop working and must be printed again.

## Scan a sticker

If you are not signed in, you sign in and come back. A member of the home goes to the page of the
object, View only members included. Anyone else sees "Page not found", the same page as for a
sticker that was revoked, deleted or never issued.

If a sticker is lost, photographed or shared, open the label and press **Make a new label** (the old
sticker stops opening anything) or **Revoke the label**.

## Report a problem

Every member has **Report a problem**, on the page of a room, an item or a stock item (the place is
then filled in), on the list of reports and after scanning a sticker. Fill in *What is wrong?*
(required), *Where?* (a room, an item or a stock item) and a photo, both optional. The photo is
stripped of its location and counts in the storage of the home.

A report is not a task: it has no date and no manager, and may stay open as long as nobody decides.
A person who may write opens it on the **Problems** screen, or from the line on **To do**, and
chooses:

- **Make it a task**: a task with the same title and place, no date, linked to the report. The page
  of the task shows who reported, when, the text and the photo. The task list and To do mark such a
  task with a **Photo** label when the report has one;
- **Mark as resolved** or **Close without action**;
- **Reopen**, if a closed report comes back.

The person who reported sees their own reports under **Reported by me** and nothing of anyone
else's.

## Be told

When a report is sent, a message goes to the members who may write, whose account is active and who
added a notification channel (see [Notifications](notifications.md)), except the person who
reported. It holds the title typed by the reporter, the name of the home and, when the server has a
public address, a link. Quiet hours apply: the report is on To do in the morning. Nothing is sent
when notifications are off on the server. Labels and reports are part of the [export of the
home](../administration/data.md) and are erased with it.

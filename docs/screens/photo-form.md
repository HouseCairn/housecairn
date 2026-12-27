# Add a photo

The form to add a photo of a room or of an item. Managers and Members only. From a phone, the file
field offers the camera and the gallery. The form once sent leads back to the room or the item.

| Field | Content |
| --- | --- |
| Photo | A JPEG, PNG or WebP image, 10 MB at most by default (see [Rooms and items](../guides/rooms-and-items.md)). |
| Caption | Optional, 200 characters at most. |
| Category | **General** (the default), **Behind the walls**, **Before the work**, **After the work** or **Other**. |

HouseCairn checks the content of the file, not its name. It then writes the image again: the location
and every other piece of information stored in the file are removed, a photo taken in portrait is turned
upright and an image over 2,560 pixels is reduced. A room or an item holds 30 photos at most. Only
members of the home open a photo. **Delete**, under a thumbnail, takes the photo off the screens; its file is erased when deleted records are purged.

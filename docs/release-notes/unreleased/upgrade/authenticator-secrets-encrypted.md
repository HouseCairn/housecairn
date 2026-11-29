---
orphan: true
nosearch: true
---

- **Security: the secrets of the authenticator apps and of the recovery codes are encrypted
  in the database.** They were stored in the clear, so a copy of the database gave every
  recovery code and every code of the apps. They are now encrypted with a key of their own
  derived from `SECRET_KEY`, and the update encrypts those already set: nobody sets them
  again. Removing a former key from `SECRET_KEY_FALLBACKS`, or restoring under another key,
  now also stops the apps and the recovery codes set before; passkeys keep working. See
  [Rotate the key](../../../administration/settings.md#rotate-the-key).

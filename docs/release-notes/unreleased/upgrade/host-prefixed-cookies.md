---
orphan: true
nosearch: true
---

- **New cookie names: everyone signs in again once.** On an instance served at the root over
  HTTPS, the cookies take the `__Host-` prefix, so a browser signed in before the update is
  signed out, and a form opened before it is refused once: load the page again. The language
  chosen on the sign-in page goes back to the browser's once; the language a signed-in person
  chose in their display preferences does not change. A browser already known to an account
  stays known: its next sign-in sends no "new sign-in" alert. The phones of the mobile app and
  the API tokens stay connected. Under a path prefix, nothing changes
  ([Cookie names](../../../administration/url-prefix.md#cookie-names)).

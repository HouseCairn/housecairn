---
orphan: true
nosearch: true
---

- **Security: a code of the authenticator app opens one sign-in only.** With the default cache,
  each web process kept its own list of used codes, so a code used on one was accepted again on
  the other for the rest of its 30 seconds. The step of each accepted code is now kept in the
  database, whatever the cache. See [Security and sign-in](../../../screens/security-and-sign-in.md).

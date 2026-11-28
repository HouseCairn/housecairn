---
orphan: true
nosearch: true
---

- **Everyone signs in again once.** A browser signed in before the update is signed out at its
  next request, so that every session has its start and can be ended from the list of
  [Sessions](../../../screens/sessions.md). The phones of the mobile app and the API tokens stay
  connected. Two optional variables set the limits of a session, `HOUSECAIRN_SESSION_IDLE_DAYS`
  (7 by default) and `HOUSECAIRN_SESSION_MAX_DAYS` (30): see
  [Sessions](../../../administration/settings.md#sessions).

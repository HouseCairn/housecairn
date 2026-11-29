---
orphan: true
nosearch: true
---

- **Security: a phone signs in again after 90 days.** A phone of the mobile app now signs in again
  in the browser 90 days after it was connected, however often it was used; renewing its access
  no longer pushes this limit back. The phone keeps its homes and what it has not sent, and the
  [Connected apps](../../../screens/api-tokens.md#connected-apps) list shows it as expired. A
  phone connected more than 90 days before the update signs in again at its next renewal. The
  administrator sets another number of days with `HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS`: see
  [Mobile app](../../../administration/settings.md#mobile-app). OAuth tokens issued by the server
  are no longer written to the log, even with `LOG_LEVEL=DEBUG`.

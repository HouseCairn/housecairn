---
orphan: true
nosearch: true
---

- **Cookies that no other host can set.** Served at the root of a host name over HTTPS, the
  session, CSRF, language, known device and messages cookies are now named with the `__Host-`
  prefix, such as `__Host-sessionid`. A browser keeps such a cookie only when it is secure,
  for the whole host and for no other: another site of the same domain, or a page over plain
  HTTP, can no longer set or replace it. The language cookie is now secure too. Under a path
  prefix, Home Assistant's Ingress included, and over plain HTTP, the names stay as they were
  ([Cookie names](../../../administration/url-prefix.md#cookie-names),
  [ADR 0099](../../../adr/0099-host-prefix-of-the-cookies.md)).

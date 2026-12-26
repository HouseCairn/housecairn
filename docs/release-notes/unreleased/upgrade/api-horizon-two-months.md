---
orphan: true
nosearch: true
---

- **Default horizon of Today: two months.** For a person who never saved a display preference, `GET /api/v1/me/display-preferences/` now returns `horizon_days` `60` instead of `7`, and `GET /api/v1/homes/<id>/today/` looks 60 days ahead instead of 7. A client that expected a week must read `horizon_days`, or ask the person to save `7`. Saved choices are unchanged. See the [API](../../../api/index.md).

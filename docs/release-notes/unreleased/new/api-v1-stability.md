---
orphan: true
nosearch: true
---

- **A stable API.** Every change to the code is now checked against the API schema of the
  last release, published with this documentation: version 1 of the API only gets additions,
  and a field, a route or a status that a client relies on can no longer go unnoticed. The
  rules, and the deprecation period proposed for what is to go (two minor releases and six
  months), are in [Stability of the API](../../../api/index.md#stability-of-the-api)
  ([ADR 0096](../../../adr/0096-contract-of-the-api-v1-checked-against-the-last-release.md)).

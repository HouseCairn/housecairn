# 0096. The contract of /api/v1 is checked against the schema of the last release

- Status: accepted for the check (reference, oasdiff, CI step, exceptions); **proposed** for the
  deprecation period (two minor releases and six months), which is a decision of the
  maintainer, taken with the pull request of this record.
- Date: 2026-11-28
- Amends: [0004](0004-versioned-rest-api.md) ("v1 only gets additive changes", "a
  deprecation period" without a figure)
- Related: [0014](0014-continuous-integration-and-supply-chain.md) (the CI checks),
  [0077](0077-sync-api-for-the-mobile-app.md) (the mobile app, the first client that
  outlives a release)

## Context

0004 promises that version 1 of the API only gets additive changes, and that a breaking
change goes to `/api/v2/` after a deprecation period. Nothing held it: the CI only checked
that the schema is valid (`spectacular --validate`). A field renamed in a serializer, a
`201` turned into a `200`, a filter made required, or a value taken out of a list of
choices, passed every check, and the first to see it would have been a phone that has not
been updated. An audit that compared the schemas of 0.4.0 and of the code of 0.6.0 found
nothing lost (201 to 204 operations, nine fields added), but only because nobody had broken
anything yet.

The period of 0004 had no figure, so a client could not know how long a deprecated route
would stay.

## Decision

- **A reference schema per version of the API.** `docs/_static/schemas/openapi-v1.json`
  is the OpenAPI schema of the last release, written by
  `python scripts/check_api_contract.py --update`, which runs the same
  `manage.py spectacular --format openapi-json --validate --fail-on-warn` as the
  documentation build. The output is deterministic: two runs on the same code give the
  same bytes. It is published with the documentation, like the schemas of the export.
- **It is written again in the pull request of each release**, from the code of the
  version, and never in between: every change merged between two releases is compared to
  what was published, so a pull request that adds a route does not touch it.
- **oasdiff compares them**, in the `Django and repository checks` job, which is already
  required: no new required check. A change of level `error` or `warning` fails the step;
  an `info` change (a route, a parameter, an optional request field, a response field
  added) passes and is listed in the log. The message of a failure says what to do.
- **Three levels raised, one lowered** (`scripts/api_contract/severity-levels.txt`).
  drf-spectacular marks a field that a request may leave out as optional in the response
  too, while the server always returns it: removing it is a break, which oasdiff counts as
  `info`. The same holds for a response field that becomes write-only and for a value
  removed from a list of choices of a response. A value added to such a list, an `error`
  for oasdiff, passes: a client of this API accepts a value it does not know (below).
- **A wanted break is a new version or a written exception.** The new behaviour is added
  beside the old one and the old one is deprecated (below), or goes to `/api/v2/`, v1
  staying as it is; otherwise the maintainer accepts it with one line per change in
  `scripts/api_contract/exceptions.txt`, with its reason, in the same pull request. The
  lines go at the next release, when the reference is written again.
- **Deprecation (proposed).** A route, a field or a parameter of v1 that is to go is first
  deprecated: `deprecated: true` in the schema, an entry in the release notes, and on a
  route a sunset date (`x-sunset`, `YYYY-MM-DD`) with the `Deprecation` (RFC 9745) and
  `Sunset` (RFC 8594) headers on its answers. It stays **at least two minor releases and
  six months**, whichever is later. The check holds the dates of routes: a route
  deprecated without a sunset date, or with one less than 183 days ahead, fails, and so
  does its removal before that date (oasdiff, `--deprecation-days-stable 183`). It cannot
  count releases, nor follow the sunset of a field: the removal of a field, after its
  period, is an exception line, and the review checks the two releases. The same period
  applies to `/api/v1/` as a whole once `/api/v2/` is published.
- **Clients read tolerantly**: they ignore a response field they do not know and accept a
  value of a list of choices they do not know. Both are additions, which v1 keeps making.

### Why oasdiff

The rule of the project is to reuse a maintained tool rather than write one. oasdiff
(Apache-2.0, compatible with the AGPL) is maintained (six releases in November 2026), knows
OpenAPI 3.1, follows `$ref`, `allOf` and the shared components, and has several hundred rules,
where a script of ours would have covered the seven kinds of break we thought of. It is one
static binary, pinned by version and SHA-256 in `.github/actions/install-oasdiff` (the
release is taken at least 7 days old, as the cooldown of Dependabot), downloaded by the
job, like Grype (0015). Its network uses are the loading of external references, turned
off, and an option that uploads a comparison to oasdiff.com (`--open`), never passed; its
`go.mod` has no telemetry module. No configuration file of the working directory is read.

`scripts/check_api_contract.py` only generates the schema, calls `oasdiff changelog` with
the levels and the exceptions, and sorts its JSON output. The tests change a copy of the
reference once for each kind of break (a route, an operation, a response field removed or
renamed, a type changed, a request field made required, a value of a list removed, a
success status changed, a parameter made required) and check that it fails, and that
additions pass.

Considered and left: a Python package (we found none, maintained, that compares OpenAPI 3.1
with this coverage); comparing the schemas byte for byte (every addition would fail); `oasdiff
breaking` (same rules, but the additions would not be listed).

## Consequences

- A pull request that breaks the API fails `Django and repository checks` with the list of
  breaks and what to do. One that adds to it passes and lists what it added.
- The release pull request has one more step: `--update`, then the reference changes in
  the same diff as the version, and the exception lines are removed.
- Locally, the check needs oasdiff, of the version of the action; without it the script
  says so, and its tests are skipped (the job sets `HOUSECAIRN_REQUIRE_OASDIFF`, so that
  they run there).
- No route is deprecated today: the headers are added with the first deprecation.
- A new version of oasdiff may report a change differently: an exception line, which must
  match the whole text, may then have to be written again. Exceptions only live until the
  next release, so few are ever kept.

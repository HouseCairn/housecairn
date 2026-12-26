---
orphan: true
nosearch: true
---

- **The Coolify file follows `edge`.** `deploy/coolify/docker-compose.yaml` now runs `ghcr.io/housecairn/housecairn:edge` with `pull_policy: always`, instead of the latest release pinned by its digest: a Coolify resource created from the repository takes, at each deployment, the image of the latest commit on `main`, the development version, migrations included. This image is not published nor signed as a version: no release notes, a tag that moves at every merge, and a provenance that names the `main` branch, not a release. `compose.yaml` stays on the release. To keep a Coolify instance on releases, pin the version and its digest as described in [Version of the image](../../../administration/coolify.md#version-of-the-image), before its next deployment.

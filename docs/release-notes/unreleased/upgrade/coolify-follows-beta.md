---
orphan: true
nosearch: true
---

- **The Coolify file follows `beta`.** `deploy/coolify/docker-compose.yaml` now runs `ghcr.io/housecairn/housecairn:beta` with `pull_policy: always`, instead of `edge`. `beta` is the newest of the beta pre-releases and of the releases, so it is never older than the latest release; it moves at each pre-release or release, not at each commit on `main`. Its image is published and signed like a release, with a provenance that names the tag. A Coolify resource created from the repository takes it at its next deployment. An instance that already ran `edge` may hold migrations that `beta` does not have: [back up](../../../administration/backup.md) before that deployment, or wait for the next pre-release or release. `compose.yaml` is unchanged, and still pins a release by its digest. To keep a Coolify instance on one version, pin it as described in [Version of the image](../../../administration/coolify.md#version-of-the-image).

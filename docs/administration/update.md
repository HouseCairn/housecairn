# Update

1. Read the [release notes](../release-notes.md) of the new version.
2. [Back up](backup.md) `/data`.
3. Change the tag (and digest) in `compose.yaml`,
   [verify the new image](../security/verify-image.md), then:

   ```sh
   docker compose pull
   docker compose up -d
   ```

Migrations run at start. Going back to an older version after its migrations
have run needs the backup.

On Coolify, see [Deploy with Coolify](coolify.md#update).

## Tags

| Tag | Points to |
| --- | --- |
| `X.Y.Z` | A release. |
| `X.Y` | The most recently published `X.Y.*` release. |
| `latest` | The most recently published release (never a pre-release). |
| `beta` | The newest beta pre-release, or the newest release once it is newer. |
| `X.Y.Z-beta.N` | A beta pre-release. |
| `X.Y.Z-rc.N` | A pre-release. |
| `edge` | The latest commit on `main`: for testing, not for production. |
| `sha-<commit>` | The image built from that commit. |

Pin a version and its digest in production; a tag can move, a digest cannot.

## Pre-releases

A beta pre-release, such as `1.0.0-beta.1`, lets you try the next version
before it is released. It is signed and published like a release, but it never
moves `latest` nor `X.Y`: an instance on `latest` or `X.Y` stays on the
release. The About screen shows the number of the image, `1.0.0-beta.1`.

To follow the betas, pin `X.Y.Z-beta.N` and its digest, as for a release, and
read the release notes of each one. `beta` names the newest of them; when the
release comes, `beta` moves to it, and then to each newer release, until the
next beta. So an instance on `beta` is not older than one on `latest`, except
after a version tag whose publication failed: its number is skipped, and `beta`
waits for the next greater version.

A pre-release can change what the previous one stored, and its migrations run
like those of a release: back up `/data` before each one. Going back from a
pre-release to the release before it needs that backup.

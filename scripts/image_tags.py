"""Tags and version of the container image for a Git ref (docs/adr/0015).

- push to `main`: `edge` and `sha-<short>`; version `edge-<short>`;
- release tag `vX.Y.Z`: `X.Y.Z`, `X.Y`, `latest` and `sha-<short>`, and `beta`
  when it is the newest of the releases and beta pre-releases;
- beta pre-release tag `vX.Y.Z-beta.N`: `X.Y.Z-beta.N` and `sha-<short>`, and
  `beta` when it is the newest of the releases and beta pre-releases;
- any other pre-release tag `vX.Y.Z-<pre>`: `X.Y.Z-<pre>` and `sha-<short>` only.

A pre-release never moves `latest` nor `X.Y`: they always point to a final
release. `beta` points to the newest of the beta pre-releases and the releases,
so that it is never older than `latest`; whether a tag is the newest is decided
on the list of the `v*` tags of the repository (`--tags-file`), which must hold
the tag being published. Without that list, `beta` is never published.

With `--pyproject`, a release or pre-release tag must name the version of
`pyproject.toml`, written there in its canonical PEP 440 form: `v1.2.3` for
`1.2.3`, `v1.0.0-beta.1` for `1.0.0b1`, `v1.0.0-rc.2` for `1.0.0rc2`
(`version_of_tag`).

Usage: python scripts/image_tags.py <ref> <commit sha> [--tags-file <file>] [--pyproject <file>]
Prints `version=<version>` and `tags=<tag> <tag> ...`, the format of
`$GITHUB_OUTPUT`. Any other ref is an error: nothing is published for it.
"""

import argparse
import re
import sys
import tomllib
from collections.abc import Iterable
from pathlib import Path

_NUMBER = r"(?:0|[1-9]\d*)"
_CORE = rf"(?P<major>{_NUMBER})\.(?P<minor>{_NUMBER})\.(?P<patch>{_NUMBER})"
RELEASE = re.compile(rf"^refs/tags/v{_CORE}$")
BETA = re.compile(rf"^refs/tags/v(?P<version>{_CORE}-beta\.(?P<beta>{_NUMBER}))$")
PRERELEASE = re.compile(
    r"^refs/tags/v(?P<version>(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)-[0-9A-Za-z.-]+)$"
)
SHA = re.compile(r"^[0-9a-f]{40}$")
# The pre-releases that have a PEP 440 form, and that form's letters.
PEP440_PRE = {"alpha": "a", "beta": "b", "rc": "rc"}
TAG_VERSION = re.compile(rf"^{_CORE}(?:-(?P<label>alpha|beta|rc)\.(?P<number>{_NUMBER}))?$")


def _channel_key(ref: str) -> tuple[int, int, int, int, int] | None:
    """Order of a release or beta pre-release ref; None for any other ref.

    SemVer order: `1.0.0-beta.2` < `1.0.0-beta.10` < `1.0.0` < `1.0.1-beta.1`.
    """
    if release := RELEASE.fullmatch(ref):
        major, minor, patch = (int(n) for n in release.group("major", "minor", "patch"))
        return major, minor, patch, 1, 0
    if beta := BETA.fullmatch(ref):
        major, minor, patch, number = (
            int(n) for n in beta.group("major", "minor", "patch", "beta")
        )
        return major, minor, patch, 0, number
    return None


def is_newest(ref: str, known: Iterable[str]) -> bool:
    """Whether `ref` is the newest of the releases and beta pre-releases of `known`.

    `known` is every tag of the repository, as `refs/tags/<name>`; it must hold `ref`,
    so that an empty or truncated list is an error rather than a moved `beta`.
    """
    own = _channel_key(ref)
    if own is None:
        return False
    known = list(known)
    if ref not in known:
        raise ValueError(f"the list of the tags of the repository lacks {ref!r}")
    others = [key for key in map(_channel_key, known) if key is not None]
    return own >= max(others)


def image_tags(ref: str, sha: str, known: Iterable[str] | None = None) -> tuple[str, list[str]]:
    """(version, tags) for this ref; ValueError if nothing is published for it.

    `known`: the tags of the repository (`refs/tags/<name>`), which decide `beta`;
    None publishes no `beta`.
    """
    # fullmatch: `match` with `$` would also accept a trailing line break.
    if not SHA.fullmatch(sha):
        raise ValueError(f"not a full commit SHA: {sha!r}")
    short = sha[:7]
    if ref == "refs/heads/main":
        return f"edge-{short}", ["edge", f"sha-{short}"]
    beta = ["beta"] if known is not None and is_newest(ref, known) else []
    if release := RELEASE.fullmatch(ref):
        major, minor, patch = release.group("major", "minor", "patch")
        version = f"{major}.{minor}.{patch}"
        return version, [version, f"{major}.{minor}", "latest", *beta, f"sha-{short}"]
    if prerelease := PRERELEASE.fullmatch(ref):
        version = prerelease.group("version")
        return version, [version, *beta, f"sha-{short}"]
    raise ValueError(f"no image is published for {ref!r}")


def version_of_tag(version: str) -> str:
    """The PEP 440 form of the version of a tag: `1.0.0-beta.1` -> `1.0.0b1`.

    ValueError for a pre-release without a PEP 440 form (other than alpha, beta, rc).
    """
    match = TAG_VERSION.fullmatch(version)
    if not match:
        raise ValueError(f"{version!r} has no PEP 440 form (X.Y.Z, X.Y.Z-alpha|beta|rc.N)")
    core = ".".join(match.group("major", "minor", "patch"))
    if match["label"] is None:
        return core
    return f"{core}{PEP440_PRE[match['label']]}{match['number']}"


def pyproject_version(path: Path) -> str:
    with path.open("rb") as file:
        version = tomllib.load(file)["project"]["version"]
    if not isinstance(version, str):
        raise ValueError(f"no version in {path}")
    return version


def check_version(ref: str, version: str, pyproject: Path) -> None:
    """ValueError unless the tag `ref` names the version of `pyproject`."""
    if not ref.startswith("refs/tags/"):
        return
    expected = version_of_tag(version)
    written = pyproject_version(pyproject)
    if written != expected:
        raise ValueError(f"{ref} is version {expected} (PEP 440), pyproject.toml says {written!r}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ref")
    parser.add_argument("sha")
    parser.add_argument(
        "--tags-file",
        type=Path,
        help="The tags of the repository, one `refs/tags/<name>` per line (decides `beta`).",
    )
    parser.add_argument(
        "--pyproject", type=Path, help="Fail unless a tag names the version of this file."
    )
    try:
        args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        known = None
        if args.tags_file is not None:
            lines = args.tags_file.read_text(encoding="utf-8").splitlines()
            known = [line.strip() for line in lines if line.strip()]
        version, tags = image_tags(args.ref, args.sha, known)
        if args.pyproject is not None:
            check_version(args.ref, version, args.pyproject)
    except (OSError, KeyError, tomllib.TOMLDecodeError, ValueError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 1
    sys.stdout.write(f"version={version}\ntags={' '.join(tags)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

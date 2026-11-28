"""Fail when the OpenAPI schema of the code breaks the contract of `/api/v1` (docs/adr/0096).

Usage:
  python scripts/check_api_contract.py                # the schema of the code, checked
  python scripts/check_api_contract.py --head <file>  # a schema already generated, checked
  python scripts/check_api_contract.py --update       # write the reference (release)

The reference, `docs/_static/schemas/openapi-v1.json`, is the schema of the last release.
It is written again, from the code of the version, in the pull request of each release:
between two releases, every change to the API is compared to what was published.

The comparison is made by oasdiff (`oasdiff changelog`), pinned by version and checksum in
`.github/actions/install-oasdiff`. A change of level `error` or `warning` breaks the
contract and fails; an `info` change (an endpoint, a parameter, a field added) passes and
is listed. Two files sit next to this script:

- `api_contract/severity-levels.txt` raises to `error` what oasdiff counts as `info` but
  breaks a client of this API: the schema marks a field that a client may leave out of a
  request as optional in the response too, while the server always returns it.
- `api_contract/exceptions.txt` lists the breaks the maintainer accepted, one line each,
  as this script prints it without the rule in brackets (`<METHOD> <path> <text of the
  change>`, the whole text: oasdiff compares the line, not a part of it), with a comment
  that says why and in which pull request.

oasdiff is found with `--oasdiff`, then `$OASDIFF`, then on the `PATH`.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

REPO_DIR = Path(__file__).resolve().parents[1]
REFERENCE = REPO_DIR / "docs" / "_static" / "schemas" / "openapi-v1.json"
CONFIG_DIR = Path(__file__).resolve().parent / "api_contract"
SEVERITY_LEVELS = CONFIG_DIR / "severity-levels.txt"
EXCEPTIONS = CONFIG_DIR / "exceptions.txt"
# A deprecated endpoint carries a sunset date (`x-sunset`) at least this many days ahead,
# and is only removed after it (docs/api/index.md, docs/adr/0096).
DEPRECATION_DAYS = 183
# oasdiff levels in its JSON output.
INFO = 1

ADVICE = """\
The API schema breaks the contract of /api/v1 (docs/api/index.md#stability-of-the-api).

If the break is a mistake, change the code so the schema keeps what it published.
If it is wanted, either:
- add the new behaviour beside the old one (a new field, a new route) and deprecate the
  old one with a sunset date, as docs/api/index.md says; or
- serve it in a new version of the API (/api/v2/), v1 staying as it is; or
- ask the maintainer for an exception: each line above, without its [rule], in
  scripts/api_contract/exceptions.txt, with the reason, in the same pull request.
"""


class ContractError(Exception):
    """oasdiff or the schema generation could not run."""


def find_oasdiff(given: str | None) -> str:
    candidate = given or os.environ.get("OASDIFF") or shutil.which("oasdiff")
    if not candidate or not Path(candidate).is_file():
        raise ContractError(
            "oasdiff not found: install the version pinned in "
            ".github/actions/install-oasdiff/action.yml, then pass --oasdiff or set OASDIFF."
        )
    return candidate


def generate_schema(target: Path) -> None:
    """Write the schema of the code, as the documentation build does."""
    env = {**os.environ, "DEBUG": "true"}
    command = [
        sys.executable,
        str(REPO_DIR / "manage.py"),
        "spectacular",
        "--format",
        "openapi-json",
        "--validate",
        "--fail-on-warn",
        "--file",
        str(target),
    ]
    result = subprocess.run(command, cwd=REPO_DIR, env=env, check=False)  # noqa: S603
    if result.returncode != 0:
        raise ContractError("manage.py spectacular failed: the schema is not valid.")


def changes(
    oasdiff: str,
    base: Path,
    revision: Path,
    severity_levels: Path = SEVERITY_LEVELS,
    exceptions: Path = EXCEPTIONS,
) -> list[dict[str, Any]]:
    """Every change from `base` to `revision`, as oasdiff reports it."""
    command = [
        oasdiff,
        "changelog",
        str(base),
        str(revision),
        "--format",
        "json",
        # The schema has no external reference; never fetch one.
        "--allow-external-refs=false",
        "--severity-levels",
        str(severity_levels),
        "--err-ignore",
        str(exceptions),
        "--warn-ignore",
        str(exceptions),
        "--deprecation-days-stable",
        str(DEPRECATION_DAYS),
    ]
    # No `.oasdiff.*` file of the working directory is read: the flags are the whole setup.
    env = {key: value for key, value in os.environ.items() if key != "OASDIFF_CONFIG"}
    with tempfile.TemporaryDirectory() as empty:
        result = subprocess.run(  # noqa: S603
            command, capture_output=True, text=True, check=False, cwd=empty, env=env
        )
    if result.returncode != 0:
        raise ContractError(f"oasdiff failed: {result.stderr.strip() or result.stdout.strip()}")
    output = result.stdout.strip()
    found = json.loads(output) if output else []
    if not isinstance(found, list):
        raise ContractError("oasdiff did not return a list of changes.")
    return found


def describe(change: dict[str, Any]) -> str:
    return (
        f"{change.get('operation', '')} {change.get('path', '')} {change.get('text', '')} "
        f"[{change.get('id', '')}]"
    ).strip()


def split(found: Sequence[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """The breaks, then the changes that keep the contract (additions)."""
    breaks = [describe(change) for change in found if int(change.get("level", 0)) > INFO]
    kept = [describe(change) for change in found if int(change.get("level", 0)) <= INFO]
    return breaks, kept


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--head", type=Path, help="schema to check (default: generated)")
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--oasdiff", help="path of the oasdiff binary")
    parser.add_argument("--update", action="store_true", help="write the reference from the code")
    args = parser.parse_args(argv)

    try:
        if args.update:
            generate_schema(args.reference)
            sys.stdout.write(f"Reference written: {args.reference}\n")
            return 0
        oasdiff = find_oasdiff(args.oasdiff)
        with tempfile.TemporaryDirectory() as directory:
            head = args.head
            if head is None:
                head = Path(directory) / "openapi.json"
                generate_schema(head)
            found = changes(oasdiff, args.reference, head)
    except ContractError as error:
        sys.stderr.write(f"error: {error}\n")
        return 2

    breaks, kept = split(found)
    if kept:
        sys.stdout.write(f"{len(kept)} change(s) that keep the contract:\n")
        for line in kept:
            sys.stdout.write(f"  + {line}\n")
    if breaks:
        sys.stderr.write(f"{len(breaks)} break(s) of the contract:\n")
        for line in breaks:
            sys.stderr.write(f"  ! {line}\n")
        sys.stderr.write(f"\n{ADVICE}\n")
        return 1
    sys.stdout.write("The API schema keeps the contract of /api/v1.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

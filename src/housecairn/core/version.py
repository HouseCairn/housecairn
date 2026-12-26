"""The version of the application, from one source: `version` in pyproject.toml.

Where the project is installed as a package (tests, a development environment), its
metadata carries that number. The container image does not install it (docs/adr/0015:
its source is on PYTHONPATH, so no unlocked build backend is downloaded), but it ships
pyproject.toml next to the source: the number is read there.

pyproject.toml writes a pre-release in its canonical PEP 440 form (`1.0.0b1`), which
the package metadata also carries; the screens show it in the form of its Git tag and
image tag (`1.0.0-beta.1`, docs/adr/0015), so that an administrator reads the same
number in the About screen and in the image they run.
"""

import re
import tomllib
from functools import cache
from importlib import metadata
from pathlib import Path

# src/housecairn/core/version.py -> the root of the checkout, /app in the image.
PYPROJECT = Path(__file__).resolve().parents[3] / "pyproject.toml"

UNKNOWN = "dev"

# A PEP 440 pre-release in canonical form, and the label of its tag (scripts/image_tags.py).
_PRE_RELEASE = re.compile(r"(?P<core>\d+\.\d+\.\d+)(?P<letters>a|b|rc)(?P<number>\d+)")
_TAG_LABELS = {"a": "alpha", "b": "beta", "rc": "rc"}


@cache
def application_version() -> str:
    try:
        number = metadata.version("housecairn")
    except metadata.PackageNotFoundError:
        number = _from_pyproject(PYPROJECT)
    return tag_form(number)


def tag_form(number: str) -> str:
    """The version as its tag names it: `1.0.0b1` -> `1.0.0-beta.1`; others unchanged."""
    match = _PRE_RELEASE.fullmatch(number)
    if not match:
        return number
    return f"{match['core']}-{_TAG_LABELS[match['letters']]}.{match['number']}"


def _from_pyproject(path: Path) -> str:
    try:
        with path.open("rb") as file:
            project = tomllib.load(file).get("project", {})
    except (OSError, tomllib.TOMLDecodeError):
        return UNKNOWN
    version = project.get("version")
    if project.get("name") != "housecairn" or not isinstance(version, str) or not version:
        return UNKNOWN
    return version

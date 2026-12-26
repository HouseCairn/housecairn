"""The About screen shows the version of the application: `version` in pyproject.toml.

A pre-release is written there in its canonical PEP 440 form (`1.0.0b1`) and shown in
the form of its tag (`1.0.0-beta.1`, docs/adr/0015).
"""

import re
import tomllib
from collections.abc import Iterator
from importlib import metadata
from pathlib import Path

import pytest
from django.test import Client
from django.urls import reverse
from packaging.version import Version

from housecairn.core import version
from scripts import image_tags

ROOT = Path(__file__).parent.parent
WRITTEN = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
EXPECTED = version.tag_form(WRITTEN)


@pytest.fixture(autouse=True)
def fresh_version() -> Iterator[None]:
    version.application_version.cache_clear()
    yield
    version.application_version.cache_clear()


@pytest.fixture
def not_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The container image: the source is on PYTHONPATH, the package is not installed."""

    def missing(name: str) -> str:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(version.metadata, "version", missing)


def about(client: Client, language: str) -> str:
    response = client.get(reverse("about"), headers={"accept-language": language})
    assert response.status_code == 200
    return response.text


@pytest.mark.django_db
def test_the_version_of_pyproject_is_shown(client: Client) -> None:
    assert f'<p class="about-version">Version {EXPECTED}</p>' in about(client, "en")


@pytest.mark.django_db
def test_the_label_is_translated(client: Client) -> None:
    assert f'<p class="about-version">Version {EXPECTED}</p>' in about(client, "fr")


@pytest.mark.django_db
@pytest.mark.usefixtures("not_installed")
def test_without_the_package_the_number_comes_from_pyproject(client: Client) -> None:
    html = about(client, "en")
    assert f'<p class="about-version">Version {EXPECTED}</p>' in html
    assert "Version dev" not in html


@pytest.mark.usefixtures("not_installed")
def test_pyproject_is_the_file_the_image_ships() -> None:
    # The Dockerfile copies pyproject.toml to /app, the parent of src/.
    assert ROOT.resolve() / "pyproject.toml" == version.PYPROJECT
    assert version.application_version() == EXPECTED


@pytest.mark.parametrize(
    "content",
    [
        "",
        "not toml [",
        '[project]\nname = "other"\nversion = "1.0"\n',
        '[project]\nname = "housecairn"\n',
        '[project]\nname = "housecairn"\nversion = ""\n',
    ],
)
def test_an_unreadable_pyproject_gives_dev(tmp_path: Path, content: str) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text(content)
    assert version._from_pyproject(path) == "dev"


def test_a_missing_pyproject_gives_dev(tmp_path: Path) -> None:
    assert version._from_pyproject(tmp_path / "pyproject.toml") == "dev"


def test_the_number_is_not_written_in_the_template() -> None:
    template = ROOT / "src/housecairn/templates/core/about.html"
    assert EXPECTED not in template.read_text()


def test_pyproject_writes_the_canonical_pep_440_form() -> None:
    # `1.0.0b1`, not `1.0.0-beta.1`: the form the package metadata and uv.lock carry,
    # so that the installed package and the image read the same number.
    assert str(Version(WRITTEN)) == WRITTEN
    assert re.fullmatch(r"\d+\.\d+\.\d+((a|b|rc)\d+)?", WRITTEN)


@pytest.mark.parametrize(
    ("written", "shown"),
    [
        ("0.7.0", "0.7.0"),
        ("1.0.0b1", "1.0.0-beta.1"),
        ("1.0.0b12", "1.0.0-beta.12"),
        ("1.0.0a3", "1.0.0-alpha.3"),
        ("1.0.0rc2", "1.0.0-rc.2"),
        ("dev", "dev"),
        ("1.0.0.dev1", "1.0.0.dev1"),
    ],
)
def test_a_pre_release_is_shown_as_its_tag(written: str, shown: str) -> None:
    assert version.tag_form(written) == shown


@pytest.mark.parametrize("tag", ["1.2.3", "1.0.0-beta.1", "1.0.0-alpha.0", "2.1.0-rc.10"])
def test_the_screen_and_the_image_tag_agree(tag: str) -> None:
    # scripts/image_tags.py checks that the tag names the version of pyproject.toml;
    # the About screen shows that version as the tag names it.
    written = image_tags.version_of_tag(tag)
    assert str(Version(written)) == written
    assert version.tag_form(written) == tag


@pytest.mark.django_db
@pytest.mark.usefixtures("not_installed")
def test_a_beta_is_shown_as_its_tag(
    client: Client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "housecairn"\nversion = "1.0.0b1"\n')
    monkeypatch.setattr(version, "PYPROJECT", path)
    assert '<p class="about-version">Version 1.0.0-beta.1</p>' in about(client, "en")

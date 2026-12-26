"""Scripts that build and check the documentation site (scripts/, docs/adr/0016)."""

import json
from pathlib import Path

import pytest

from scripts import (
    build_docs,
    check_docs_design,
    check_docs_site,
    check_docs_updated,
    release_notes,
)

# check_docs_updated: the documentation changes with the code


def test_view_without_docs_fails() -> None:
    found = check_docs_updated.problems(
        ["src/housecairn/homes/views.py", "tests/test_homes.py"], []
    )
    assert len(found) == 1
    assert "no-docs-needed" in found[0]


@pytest.mark.parametrize(
    "path",
    [
        "src/housecairn/homes/views.py",
        "src/housecairn/homes/urls.py",
        "src/housecairn/homes/api.py",
        "src/housecairn/urls.py",
        "src/housecairn/settings.py",
        "src/housecairn/templates/homes/home_list.html",
        "src/housecairn/templates/account/login.html",
        "compose.yaml",
        "deploy/coolify/docker-compose.yaml",
        "deploy/production.env.example",
    ],
)
def test_user_facing_files_need_docs(path: str) -> None:
    assert check_docs_updated.user_facing([path]) == [path]
    assert check_docs_updated.problems([path], []) != []


@pytest.mark.parametrize(
    "paths",
    [
        # Dependabot: dependencies, workflows, the Dockerfile.
        ["pyproject.toml", "uv.lock"],
        [".github/workflows/ci.yml", "Dockerfile", ".github/dependabot.yml"],
        # Tests, scripts, models and services are not user-facing by themselves.
        ["tests/test_homes.py", "scripts/check_signoff.py"],
        ["src/housecairn/homes/services.py", "src/housecairn/homes/models.py"],
        ["src/housecairn/tasks/locale/fr/LC_MESSAGES/django.po"],
        ["docs/screens/home.md"],
        [],
    ],
)
def test_other_changes_pass(paths: list[str]) -> None:
    assert check_docs_updated.problems(paths, []) == []


def test_docs_change_satisfies_the_rule() -> None:
    paths = ["src/housecairn/homes/views.py", "docs/screens/home.md"]
    assert check_docs_updated.problems(paths, []) == []


def test_label_is_the_escape_hatch() -> None:
    paths = ["src/housecairn/homes/views.py"]
    assert check_docs_updated.problems(paths, ["bug", "no-docs-needed"]) == []
    assert check_docs_updated.problems(paths, ["no-docs-needed-really"]) != []
    assert check_docs_updated.problems(paths, [""]) != []


def test_dependabot_is_exempt_for_its_own_pull_requests() -> None:
    paths = ["compose.yaml"]
    assert check_docs_updated.problems(paths, [], "") != []
    assert check_docs_updated.problems(paths, [], "dependabot[bot]") == []


@pytest.mark.parametrize(
    "author",
    ["Robvred", "dependabot", "dependabot[bot]-fork", "renovate[bot]", "github-actions[bot]"],
)
def test_no_other_author_is_exempt(author: str) -> None:
    assert check_docs_updated.problems(["compose.yaml"], [], author) != []


def test_main_reads_the_author(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        check_docs_updated, "changed_paths", lambda base, head, diff_filter=None: ["compose.yaml"]
    )
    monkeypatch.setenv("PR_LABELS", "")
    monkeypatch.setenv("PR_AUTHOR", "dependabot[bot]")
    assert check_docs_updated.main(["base", "head"]) == 0
    assert "Exempted" in capsys.readouterr().out
    monkeypatch.setenv("PR_AUTHOR", "Robvred")
    assert check_docs_updated.main(["base", "head"]) == 1
    monkeypatch.delenv("PR_AUTHOR")
    assert check_docs_updated.main(["base", "head"]) == 1


def test_main_reads_labels_and_diff(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        check_docs_updated,
        "changed_paths",
        lambda base, head, diff_filter=None: ["src/housecairn/homes/views.py"],
    )
    monkeypatch.setenv("PR_LABELS", "")
    assert check_docs_updated.main(["base", "head"]) == 1
    assert "nothing under docs/" in capsys.readouterr().err
    monkeypatch.setenv("PR_LABELS", "enhancement,no-docs-needed")
    assert check_docs_updated.main(["base", "head"]) == 0
    assert check_docs_updated.main(["only-one-argument"]) == 2


# check_docs_site: no external resource, links, API coverage

SCHEMA = {
    "paths": {
        "/api/v1/homes/": {"get": {"operationId": "homes_list"}},
        "/api/v1/homes/{id}/": {
            "get": {"operationId": "homes_retrieve"},
            "patch": {"operationId": "homes_partial_update"},
            "parameters": [],
        },
    }
}
PAGE = """<!doctype html><html><head>
<link rel="stylesheet" href="_static/site.css">
<link rel="canonical" href="https://docs.example.com/page/">
<link rel="alternate" hreflang="fr" href="https://docs.example.com/fr/page/">
<script src="_static/site.js" defer></script></head>
<body><h1 id="title">Title</h1>
<a href="https://example.org/">outgoing link</a>
<a href="#title">same page</a> <a href="other/#section">other page</a>
{extra}</body></html>"""
OTHER = '<!doctype html><html><body><h2 id="section">Section</h2></body></html>'


def make_site(tmp_path: Path, extra: str = "", css: str = "body { color: black; }") -> Path:
    site = tmp_path / "site"
    (site / "_static").mkdir(parents=True)
    (site / "other").mkdir()
    (site / "index.html").write_text(PAGE.format(extra=extra), encoding="utf-8")
    (site / "other" / "index.html").write_text(OTHER, encoding="utf-8")
    (site / "_static" / "site.css").write_text(css, encoding="utf-8")
    (site / "_static" / "site.js").write_text("", encoding="utf-8")
    for prefix in ("", "fr/"):
        reference = site / prefix / "api" / "reference"
        reference.mkdir(parents=True)
        ids = "".join(f'<div id="operation-{op}"></div>' for op in operation_ids())
        (reference / "index.html").write_text(f"<html><body>{ids}</body></html>", encoding="utf-8")
    return site


def operation_ids() -> list[str]:
    return check_docs_site.operation_ids(SCHEMA)


def schema_file(tmp_path: Path) -> Path:
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(SCHEMA), encoding="utf-8")
    return path


def test_clean_site_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    site = make_site(tmp_path)
    assert check_docs_site.external_resources(site) == []
    assert check_docs_site.broken_links(site) == []
    assert check_docs_site.main([str(site), str(schema_file(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert "External resources: 0" in out
    assert "3/3 operations documented" in out


@pytest.mark.parametrize(
    "extra",
    [
        '<script src="https://cdn.example.net/lib.js"></script>',
        '<script src="//cdn.example.net/lib.js"></script>',
        '<link rel="stylesheet" href="https://fonts.example.net/css?family=Font">',
        '<link rel="preload" href="https://fonts.example.net/font.woff2" as="font">',
        '<link rel="icon" href="HTTP://example.net/favicon.ico">',
        '<img src="https://img.example.net/pixel.png">',
        '<img src="local.png" srcset="local.png 1x, https://img.example.net/2x.png 2x">',
        '<iframe src="https://example.net/embed"></iframe>',
        '<video poster="https://example.net/poster.png"></video>',
        '<object data="https://example.net/file.pdf"></object>',
        '<div style="background: url(https://example.net/bg.png)"></div>',
        '<style>@import "https://fonts.example.net/css";</style>',
        '<svg><image href="https://example.net/image.svg"></image></svg>',
        '<base href="https://example.net/">',
        '<meta http-equiv="refresh" content="0; url=https://example.net/elsewhere">',
        '<META HTTP-EQUIV="Refresh" CONTENT="5;URL=\'//example.net/x\'">',
    ],
)
def test_external_resource_is_found(tmp_path: Path, extra: str) -> None:
    site = make_site(tmp_path, extra)
    assert len(check_docs_site.external_resources(site)) == 1
    assert check_docs_site.main([str(site), str(schema_file(tmp_path))]) == 1


def test_external_resource_in_css_is_found(tmp_path: Path) -> None:
    css = "@font-face { src: url('https://fonts.example.net/f.woff2'); }"
    site = make_site(tmp_path, css=css)
    assert check_docs_site.external_resources(site) == [
        "_static/site.css: https://fonts.example.net/f.woff2"
    ]


@pytest.mark.parametrize(
    "script",
    [
        'fetch("https://example.net/collect", {method: "POST"});',
        "fetch( 'https://example.net/a' )",
        "fetch(`//example.net/a`)",
        'import("https://cdn.example.net/module.js");',
        'const socket = new WebSocket("wss://example.net/socket");',
        'new EventSource("https://example.net/events")',
        'const r = new XMLHttpRequest(); r.open("GET", "https://example.net/x");',
    ],
)
def test_external_call_in_script_is_found(tmp_path: Path, script: str) -> None:
    site = make_site(tmp_path)
    (site / "_static" / "site.js").write_text(script, encoding="utf-8")
    assert len(check_docs_site.external_resources(site)) == 1
    assert check_docs_site.main([str(site), str(schema_file(tmp_path))]) == 1


@pytest.mark.parametrize(
    "script",
    [
        'fetch("searchindex.json");',
        'fetch(DOCUMENTATION_OPTIONS.URL_ROOT + "searchindex.json")',
        'import("./module.js")',
        'new WebSocket(location.origin.replace("http", "ws"))',
        'const url = "https://example.net/docs"; link.href = url;',
    ],
)
def test_local_or_dynamic_calls_in_script_pass(tmp_path: Path, script: str) -> None:
    site = make_site(tmp_path)
    (site / "_static" / "site.js").write_text(script, encoding="utf-8")
    assert check_docs_site.external_resources(site) == []


def test_relative_refresh_and_base_are_not_external(tmp_path: Path) -> None:
    extra = '<meta http-equiv="refresh" content="0; url=other/"><meta charset="utf-8">'
    site = make_site(tmp_path, extra)
    assert check_docs_site.external_resources(site) == []


def test_outgoing_links_are_not_resources(tmp_path: Path) -> None:
    site = make_site(tmp_path, '<a href="https://example.net/">elsewhere</a>')
    assert check_docs_site.external_resources(site) == []


def test_broken_links_are_found(tmp_path: Path) -> None:
    extra = '<a href="missing/">gone</a> <a href="other/#nowhere">anchor</a> <img src="nope.png">'
    site = make_site(tmp_path, extra)
    found = check_docs_site.broken_links(site)
    assert len(found) == 3
    assert any("no such anchor" in line for line in found)
    assert check_docs_site.main([str(site), str(schema_file(tmp_path))]) == 1


def test_missing_api_operation_is_found(tmp_path: Path) -> None:
    site = make_site(tmp_path)
    page = site / "fr" / "api" / "reference" / "index.html"
    page.write_text(page.read_text().replace('id="operation-homes_list"', ""), encoding="utf-8")
    total, missing = check_docs_site.missing_operations(site, schema_file(tmp_path))
    assert total == 3
    assert missing == ["fr: homes_list"]


def test_missing_site_is_an_error(tmp_path: Path) -> None:
    assert check_docs_site.main([str(tmp_path / "nothing")]) == 2


# check_docs_design: contrast, focus and the pages of the site

WHITE = (255.0, 255.0, 255.0, 1.0)
BLACK = (0.0, 0.0, 0.0, 1.0)


def test_contrast_matches_wcag() -> None:
    assert check_docs_design.contrast(BLACK, WHITE) == pytest.approx(21.0)
    assert check_docs_design.contrast(WHITE, WHITE) == pytest.approx(1.0)
    # Slate on the page background of the tokens (docs/adr/0017).
    slate = (31.0, 58.0, 61.0, 1.0)
    page = (247.0, 245.0, 241.0, 1.0)
    assert check_docs_design.contrast(slate, page) == pytest.approx(11.14, abs=0.01)


def test_translucent_layers_are_blended() -> None:
    half_black = (0.0, 0.0, 0.0, 0.5)
    grey = check_docs_design.flatten([half_black])
    assert grey[:3] == pytest.approx((127.5, 127.5, 127.5))
    # Nearest layer first: an opaque layer hides what is under it.
    assert check_docs_design.flatten([BLACK, WHITE]) == BLACK


def test_large_text() -> None:
    assert check_docs_design.is_large(24, 400)
    assert check_docs_design.is_large(18.66, 700)
    assert not check_docs_design.is_large(18.66, 600)
    assert not check_docs_design.is_large(16, 800)


def _sample(color: tuple[float, ...], size: float = 16, **extra: object) -> dict[str, object]:
    return {
        "element": "p",
        "text": "text",
        "color": list(color),
        "layers": [list(WHITE)],
        "unknown": False,
        "size": size,
        "weight": 400,
        **extra,
    }


def test_text_failures() -> None:
    grey = (150.0, 150.0, 150.0, 1.0)  # 2.96:1 on white
    mid = (118.0, 118.0, 118.0, 1.0)  # 4.54:1 on white
    failures, unknown = check_docs_design.text_failures(
        "light /",
        [
            _sample(BLACK),
            _sample(mid),
            _sample(grey),
            _sample(grey, size=32),
            _sample(grey, unknown=True),
        ],
    )
    assert [(f.ratio < 3, f.needed) for f in failures] == [(True, 4.5), (True, 3.0)]
    assert unknown == 1
    assert "light /: p 'text': 2.96:1 (needs 4.5:1)" in str(failures[0])


@pytest.mark.parametrize(
    ("focus", "problem"),
    [
        ({"style": "solid", "width": 3, "color": list(BLACK)}, None),
        ({"style": "none", "width": 0, "color": list(BLACK)}, "no visible focus outline"),
        ({"style": "solid", "width": 1, "color": list(BLACK)}, "no visible focus outline"),
        ({"style": "solid", "width": 3, "color": [230, 230, 230, 1]}, "(needs 3:1)"),
    ],
)
def test_focus_must_be_visible(focus: dict[str, object], problem: str | None) -> None:
    found = check_docs_design.focus_problem(
        "light /", {"element": "a", "layers": [list(WHITE)], **focus}
    )
    assert (found is None) if problem is None else (found is not None and problem in found)


def test_pages_of_the_site(tmp_path: Path) -> None:
    for page in ("", "guides/", "fr/", "fr/guides/", "_static/x/"):
        (tmp_path / page).mkdir(parents=True, exist_ok=True)
        (tmp_path / page / "index.html").write_text("<p>x</p>", encoding="utf-8")
    assert sorted(check_docs_design.pages_of(tmp_path)) == ["", "fr/", "fr/guides/", "guides/"]


def test_design_check_needs_a_site(tmp_path: Path) -> None:
    assert check_docs_design.main([str(tmp_path)]) == 2


def test_catalogs_lose_their_creation_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The date changes at every run: two branches would conflict on it (docs/adr/0013)."""
    catalog = tmp_path / "fr" / "LC_MESSAGES" / "guides" / "page.po"
    catalog.parent.mkdir(parents=True)
    header = 'msgid ""\nmsgstr ""\n"Language: fr\\n"\n'
    dated = header.replace('"Language', '"POT-Creation-Date: 2026-11-07 19:43+0000\\n"\n"Language')
    catalog.write_text(dated + '\nmsgid "A"\nmsgstr "B"\n', encoding="utf-8")
    monkeypatch.setattr(build_docs, "LOCALE_DIR", tmp_path)
    build_docs.drop_creation_dates("fr")
    assert catalog.read_text(encoding="utf-8") == header + '\nmsgid "A"\nmsgstr "B"\n'


# Release notes in fragments (scripts/release_notes.py, docs/release-notes/unreleased/).

NOTES = "docs/release-notes.md"
NOTES_PO = "docs/locale/fr/LC_MESSAGES/release-notes.po"
FRAGMENT = "docs/release-notes/unreleased/new/inspiration-links.md"


@pytest.mark.parametrize("edited", [[NOTES], [NOTES_PO], [NOTES, NOTES_PO, "docs/index.md"]])
def test_a_pull_request_adds_a_fragment_instead_of_editing_the_notes(edited: list[str]) -> None:
    found = check_docs_updated.problems(edited, [])
    assert len(found) == 1
    assert "Add a release notes fragment instead" in found[0]
    # A fragment, with its catalog, passes.
    fragment = [FRAGMENT, FRAGMENT.replace("docs/", "docs/locale/fr/LC_MESSAGES/")[:-3] + ".po"]
    assert check_docs_updated.problems(fragment, []) == []


def test_the_fold_a_label_or_a_base_without_fragments_may_edit_the_notes() -> None:
    edited = [NOTES, NOTES_PO]
    assert check_docs_updated.problems([*edited, FRAGMENT], [], deleted=[FRAGMENT]) == []
    readme = "docs/release-notes/unreleased/README.md"
    assert check_docs_updated.problems([*edited, readme], [], deleted=[readme]) != []
    assert check_docs_updated.problems(edited, ["release-notes-edit"]) == []
    assert check_docs_updated.problems(edited, [], fragments_on_base=False) == []
    assert check_docs_updated.problems(edited, [], "dependabot[bot]") == []
    # Both rules report: user-facing change without docs, and the edited notes.
    both = check_docs_updated.problems(["compose.yaml", NOTES], [])
    assert len(both) == 1  # docs/release-notes.md is under docs/: only the notes rule
    assert check_docs_updated.problems(["compose.yaml"], [], deleted=[FRAGMENT]) != []


NOTES_PAGE = """\
# Release notes

## Unreleased

### New

```{release-fragments} new
```

- **Older.** An entry.

### Fixed

```{release-fragments} fixed
```

### Upgrade notes

```{release-fragments} upgrade
```

## 0.0.1

### New

- **First.** An entry.
"""


def test_the_fold_writes_the_fragments_where_their_directive_was() -> None:
    texts = {"new": ["- **A.** One.\n\n", "- **B.** Two.\n\n"], "fixed": ["- **C.** Three.\n\n"]}
    page = release_notes.folded(NOTES_PAGE, texts)
    assert page.index("**A.**") < page.index("**B.**") < page.index("{release-fragments} new")
    assert page.index("{release-fragments} new") < page.index("**Older.**")
    assert page.index("**C.**") < page.index("{release-fragments} fixed")
    assert page.endswith("- **First.** An entry.\n")
    # With a version: the section takes its name, a new empty Unreleased comes above it.
    versioned = release_notes.folded(NOTES_PAGE, texts, "0.1.0")
    unreleased, rest = versioned.split("## 0.1.0\n", 1)
    assert unreleased.count("{release-fragments}") == 3
    assert "{release-fragments}" not in rest
    assert "**A.**" in rest
    assert "**A.**" not in unreleased
    assert rest.index("**A.**") < rest.index("**Older.**") < rest.index("## 0.0.1")


def test_a_pre_release_folds_into_its_own_section() -> None:
    texts = {"new": ["- **A.** One.\n\n"]}
    beta = release_notes.folded(NOTES_PAGE, texts, "1.0.0-beta.1")
    unreleased, rest = beta.split("## 1.0.0-beta.1\n", 1)
    assert unreleased.count("{release-fragments}") == 3
    assert rest.index("**A.**") < rest.index("## 0.0.1")
    # The release after it: a section of its own, above the pre-release.
    final = release_notes.folded(beta, {"fixed": ["- **B.** Two.\n\n"]}, "1.0.0")
    assert final.index("## 1.0.0\n") < final.index("**B.**") < final.index("## 1.0.0-beta.1\n")


@pytest.mark.parametrize("version", ["v1.0.0", "1.0.0b1", "1.0", "1.0.0-beta", "1.0.0-preview.1"])
def test_the_fold_takes_the_version_of_a_tag(
    version: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Refused before anything is written: the PEP 440 form or a `v` would name the section.
    # The fold itself is replaced, so that a regression cannot fold the fragments of the
    # working copy that runs the tests.
    folds: list[str | None] = []

    def fold(version: str | None) -> int:
        folds.append(version)
        return 0

    monkeypatch.setattr(release_notes, "fold", fold)
    assert release_notes.main(["fold", "--version", version]) == 2
    assert "not the version of a tag" in capsys.readouterr().err
    assert folds == []


@pytest.mark.parametrize("version", ["1.0.0", "1.0.0-beta.1", "1.0.0-rc.12", "0.10.0-alpha.0"])
def test_the_versions_of_tags_are_accepted(version: str) -> None:
    assert release_notes.VERSION.fullmatch(version)


def test_the_fold_needs_the_directive_of_a_category() -> None:
    with pytest.raises(ValueError, match="release-fragments upgrade"):
        release_notes.folded(
            NOTES_PAGE.replace("```{release-fragments} upgrade\n```\n", ""),
            {"upgrade": ["- **D.** Four.\n\n"]},
        )


def test_the_links_of_a_fragment_are_made_relative_to_the_page() -> None:
    fragment = release_notes.FRAGMENTS_DIR / "new" / "x.md"
    text = "[a](../../../guides/projects.md#links) [b](https://example.com/) [c](/index.md)"
    assert release_notes.relinked(text, fragment) == (
        "[a](guides/projects.md#links) [b](https://example.com/) [c](/index.md)"
    )


def test_every_fragment_is_a_hidden_page_with_its_catalog() -> None:
    """The fragments waiting for the next release (docs/release-notes/unreleased/README.md)."""
    for category in release_notes.CATEGORIES:
        for fragment in release_notes.fragments(category):
            text = fragment.read_text(encoding="utf-8")
            assert text.startswith("---\norphan: true\nnosearch: true\n---\n"), fragment
            assert "\n#" not in release_notes.body(fragment), fragment
            assert release_notes.catalog_of(fragment, "fr").exists(), fragment
    assert set(release_notes.CATEGORIES) == set(ext_categories())


def ext_categories() -> tuple[str, ...]:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "_ext"))
    pytest.importorskip("sphinx")
    import housecairn_docs

    return housecairn_docs.FRAGMENT_CATEGORIES

# Contributing

The rules for contributions (CLA, sign-off, checks, AI-assisted
contributions) are in [CONTRIBUTING.md](../../CONTRIBUTING.md). This page
covers the documentation.

## Documentation changes with the code

A pull request that changes what users see or configure (a screen, an
address, an API operation, a setting) updates this documentation in the same
pull request. The `Documentation updated` check fails when such a change comes
without any change under `docs/`. When no page is concerned, the maintainer
adds the `no-docs-needed` label to the pull request, and the check passes.

## Build the site locally

```sh
uv sync --locked --group docs
uv run playwright install --only-shell chromium   # once
uv run python scripts/build_docs.py
uv run python scripts/check_docs_site.py docs/_build/site
uv run python scripts/check_docs_design.py docs/_build/site
```

The site is in `docs/_build/site/`, English at its root and French under
`fr/`; open `docs/_build/site/index.html` in a browser. The build is strict:
any warning, such as a broken reference, fails it. `check_docs_design.py`
checks the contrast of every page in the light and dark themes, the keyboard
focus and reduced motion.

The site has no screenshots for now, and the CI takes none: they come back in
one dedicated change before the first public release.

Exception: the images of the README (`docs/assets/readme-*.png`) are allowed. They are taken by hand on a local instance with made-up data, never in CI, and no page of the documentation uses them.

## Translations

Pages are written in English. Their French translations are gettext catalogs,
one per page, in `docs/locale/fr/LC_MESSAGES/`. After changing a page, update
the catalogs, then translate the new strings in the `.po` files:

```sh
uv run python scripts/build_docs.py --update-catalogs
```

A string without translation is shown in English, and the French page then
says that it is not entirely translated. The build fails when a catalog lacks
a string of its page, so that the catalogs never lag behind the pages.

The strings of the application itself are in one catalog per app,
`src/housecairn/<app>/locale/fr/LC_MESSAGES/django.po`; the shared strings
(the shell, the common templates) are in the catalog of `core`. Run
`makemessages` from `src/housecairn`, for every app or for one with
`--app <name>`: each string goes to the catalog of the app that owns its file,
so two pull requests that add strings to two apps never touch the same
catalog. The compiled `django.mo` files are built from the catalogs and never
committed: after `uv sync`, and after every change of a catalog, compile them
(this needs GNU gettext):

```sh
uv run python manage.py compilemessages --ignore=.venv --ignore=docs
```

`makemessages` writes the catalog without source locations, line wrapping or
creation date, so that two branches which add strings do not conflict. If a
`.po` conflict remains, keep both sides.

## API contract

`Django and repository checks` compares the OpenAPI schema of a pull request with the
schema of the last release, `docs/_static/schemas/openapi-v1.json`, with
[oasdiff](https://github.com/oasdiff/oasdiff) (`scripts/check_api_contract.py`). Additions
pass and are listed in the log. A break fails with the list of breaks: change the code so
the schema keeps what it published, add the new behaviour beside the old one and deprecate
the old one, or ask the maintainer for an exception, a line of
`scripts/api_contract/exceptions.txt` with its reason. The rules are in
[Stability of the API](../api/index.md#stability-of-the-api).

## Release notes

Each pull request adds its own release notes entry, one fragment per
category: `docs/release-notes/unreleased/new/<topic>.md` for a new feature,
`fixed/` for a bug fix, `upgrade/` for what an administrator must do when
updating. Its French translation is in its own catalog, created by
`--update-catalogs`. Never edit `release-notes.md` nor its catalog: the
`Documentation updated` check fails such a pull request. The release notes page
shows the fragments of each category, translated, in the order of their file
names. When a version is published, the maintainer folds them into the page:

```sh
python scripts/release_notes.py fold --version 0.1.0
uv run python scripts/build_docs.py --update-catalogs
```

Then translate the heading of the version in `release-notes.po`.

Write the reference schema of the API again, from the code of the version, in the same
pull request, and empty the exceptions:

```sh
uv run python scripts/check_api_contract.py --update
```

`docs/_static/schemas/openapi-v1.json` is the schema every later pull request is compared
with ([Stability of the API](../api/index.md#stability-of-the-api),
[ADR 0096](../adr/0096-contract-of-the-api-v1-checked-against-the-last-release.md)): it
changes at each release and only then. Remove the lines of
`scripts/api_contract/exceptions.txt` (the comment at its top stays): the reference now holds
the changes they allowed. Run the command twice: the second run changes nothing.

Pin the new version and its digest in `compose.yaml` in the same pull request.
`deploy/coolify/docker-compose.yaml` stays on `beta` with `pull_policy: always`
(the maintainer's choice: the Coolify file follows the newest pre-release or release);
`tests/test_coolify_compose.py` fails if it is pinned on a release, or if
`compose.yaml` is not.

### Pre-releases

A beta of the next version is tagged `vX.Y.Z-beta.N`, `N` counting from 1. The
image workflow publishes it as `X.Y.Z-beta.N`, moves `beta` when it is the
newest beta or release, and never moves `latest` nor `X.Y`
([ADR 0015](../adr/0015-container-image-and-publication.md)). The pull request
of a pre-release differs from the one of a release in three places:

- `version` in `pyproject.toml` is written in its PEP 440 form, `1.0.0b1` for
  `v1.0.0-beta.1` (`rc` for `-rc.N`, `a` for `-alpha.N`), then `uv lock`. The
  publication fails if the tag does not name that version.
- The release notes take the version as the tag names it:
  `python scripts/release_notes.py fold --version 1.0.0-beta.1`. Each
  pre-release gets its own section; the release that follows gets the fragments
  merged since the last pre-release, and its introduction points to the sections
  of its pre-releases.
- The reference schema of the API and `scripts/api_contract/exceptions.txt` do
  not change: a pull request is compared with the schema of the last release,
  not of a pre-release. `compose.yaml` stays pinned on the last release, and the
  Coolify file stays on `beta`.

Push one version tag at a time: wait until the Image run of a tag has finished
before pushing the next one, otherwise an older run can move `beta` back.

Before pushing the tag, check that `version` in `pyproject.toml` on the tagged
commit names the version of the tag. A version tag can be neither deleted nor
moved, so a tag whose publication failed burns its number: publish the next one
(`v1.0.0-beta.2` after a failed `v1.0.0-beta.1`).

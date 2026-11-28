"""The check of the contract of /api/v1 (scripts/check_api_contract.py, docs/adr/0096).

Each test changes a copy of the reference schema the way a pull request could, and runs
the real oasdiff on it. Without oasdiff the tests are skipped, except where
`HOUSECAIRN_REQUIRE_OASDIFF` is set (the `Django and repository checks` job), where they
fail: the job installs the pinned version and runs them.
"""

import copy
import json
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scripts import check_api_contract

Schema = dict[str, Any]

_OASDIFF = os.environ.get("OASDIFF") or shutil.which("oasdiff")
_REQUIRED = bool(os.environ.get("HOUSECAIRN_REQUIRE_OASDIFF"))
_MISSING = not (_OASDIFF and Path(_OASDIFF).is_file())

if _MISSING and _REQUIRED:
    pytest.fail("HOUSECAIRN_REQUIRE_OASDIFF is set but oasdiff is not installed")

pytestmark = pytest.mark.skipif(_MISSING, reason="oasdiff is not installed")

ROOMS = "/api/v1/homes/{home_id}/rooms/"
ROOM = "/api/v1/homes/{home_id}/rooms/{room_id}/"
_REFERENCE: Schema = json.loads(check_api_contract.REFERENCE.read_text(encoding="utf-8"))


def _schemas(schema: Schema) -> Schema:
    components: Schema = schema["components"]["schemas"]
    return components


def _query(schema: Schema, name: str) -> Schema:
    for parameter in schema["paths"][ROOMS]["get"]["parameters"]:
        if parameter["name"] == name:
            found: Schema = parameter
            return found
    raise AssertionError(name)


def _check(
    tmp_path: Path, change: Callable[[Schema], None], base: Schema | None = None
) -> tuple[list[str], list[str]]:
    """The breaks and the kept changes of `change`, applied to a copy of `base`."""
    base = base or _REFERENCE
    revision = copy.deepcopy(base)
    change(revision)
    base_path = tmp_path / "base.json"
    revision_path = tmp_path / "revision.json"
    base_path.write_text(json.dumps(base), encoding="utf-8")
    revision_path.write_text(json.dumps(revision), encoding="utf-8")
    assert _OASDIFF
    return check_api_contract.split(check_api_contract.changes(_OASDIFF, base_path, revision_path))


def _remove_path(schema: Schema) -> None:
    del schema["paths"][ROOM]


def _remove_operation(schema: Schema) -> None:
    del schema["paths"][ROOMS]["post"]


def _remove_response_field(schema: Schema) -> None:
    # Optional in the schema, since a request may leave it out, but always returned.
    del _schemas(schema)["Room"]["properties"]["notes"]


def _remove_required_response_field(schema: Schema) -> None:
    room = _schemas(schema)["Room"]
    del room["properties"]["item_count"]
    room["required"].remove("item_count")


def _rename_response_field(schema: Schema) -> None:
    properties = _schemas(schema)["Room"]["properties"]
    properties["note"] = properties.pop("notes")


def _change_response_type(schema: Schema) -> None:
    _schemas(schema)["Room"]["properties"]["position"]["type"] = "string"


def _change_request_type(schema: Schema) -> None:
    _schemas(schema)["RoomRequest"]["properties"]["name"]["type"] = "integer"


def _make_request_field_required(schema: Schema) -> None:
    _schemas(schema)["RoomRequest"]["required"] = ["notes"]


def _remove_request_enum_value(schema: Schema) -> None:
    _schemas(schema)["RoomKindEnum"]["enum"].remove("garage")


def _remove_response_enum_value(schema: Schema) -> None:
    _schemas(schema)["BudgetStateEnum"]["enum"].remove("on")


def _change_success_code(schema: Schema) -> None:
    responses = schema["paths"][ROOMS]["post"]["responses"]
    responses["200"] = responses.pop("201")


def _make_parameter_required(schema: Schema) -> None:
    _query(schema, "q")["required"] = True


def _make_response_field_nullable(schema: Schema) -> None:
    _schemas(schema)["Room"]["properties"]["position"]["type"] = ["integer", "null"]


@pytest.mark.parametrize(
    ("change", "rule"),
    [
        (_remove_path, "api-path-removed-without-deprecation"),
        (_remove_operation, "api-removed-without-deprecation"),
        (_remove_response_field, "response-optional-property-removed"),
        (_remove_required_response_field, "response-required-property-removed"),
        (_rename_response_field, "response-optional-property-removed"),
        (_change_response_type, "response-property-type-changed"),
        (_change_request_type, "request-property-type-changed"),
        (_make_request_field_required, "request-property-became-required"),
        (_remove_request_enum_value, "request-property-enum-value-removed"),
        (_remove_response_enum_value, "response-property-enum-value-removed"),
        (_change_success_code, "response-success-status-removed"),
        (_make_parameter_required, "request-parameter-became-required"),
        (_make_response_field_nullable, "response-property-became-nullable"),
    ],
)
def test_a_break_fails(tmp_path: Path, change: Callable[[Schema], None], rule: str) -> None:
    breaks, _ = _check(tmp_path, change)
    assert any(line.endswith(f"[{rule}]") for line in breaks), breaks


def _add_everything(schema: Schema) -> None:
    schema["paths"]["/api/v1/homes/{home_id}/sheds/"] = copy.deepcopy(schema["paths"][ROOMS])
    for operation in schema["paths"]["/api/v1/homes/{home_id}/sheds/"].values():
        operation["operationId"] = operation["operationId"].replace("rooms", "sheds")
    schemas = _schemas(schema)
    schemas["Room"]["properties"]["colour"] = {"type": "string", "readOnly": True}
    schemas["RoomRequest"]["properties"]["colour"] = {"type": "string"}
    schemas["RoomKindEnum"]["enum"].append("veranda")
    schema["paths"][ROOMS]["get"]["parameters"].append(
        {"in": "query", "name": "kind", "schema": {"type": "string"}}
    )


def test_additions_pass_and_are_listed(tmp_path: Path) -> None:
    breaks, kept = _check(tmp_path, _add_everything)
    assert breaks == []
    rules = {line.rsplit("[", 1)[1].rstrip("]") for line in kept}
    assert {
        "endpoint-added",
        "new-optional-request-property",
        "new-optional-request-parameter",
        "request-property-enum-value-added",
    } <= rules


def test_the_same_schema_has_no_change(tmp_path: Path) -> None:
    assert _check(tmp_path, lambda schema: None) == ([], [])


def test_an_exception_lets_its_break_pass(tmp_path: Path) -> None:
    exceptions = tmp_path / "exceptions.txt"
    exceptions.write_text(
        "# Accepted in the pull request that removes the notes.\n"
        f"GET {ROOM} removed the optional property `notes` from the response"
        " with the `200` status\n",
        encoding="utf-8",
    )
    base = tmp_path / "base.json"
    revision = tmp_path / "revision.json"
    changed = copy.deepcopy(_REFERENCE)
    _remove_response_field(changed)
    base.write_text(json.dumps(_REFERENCE), encoding="utf-8")
    revision.write_text(json.dumps(changed), encoding="utf-8")
    assert _OASDIFF
    breaks, _ = check_api_contract.split(
        check_api_contract.changes(_OASDIFF, base, revision, exceptions=exceptions)
    )
    # Only the line of the exception passes; the other operations still fail.
    assert breaks
    assert not any(line.startswith(f"GET {ROOM} ") for line in breaks)
    assert any(line.startswith(f"PATCH {ROOM} ") for line in breaks)


def _deprecate(sunset: str | None) -> Callable[[Schema], None]:
    def change(schema: Schema) -> None:
        operation = schema["paths"][ROOMS]["get"]
        operation["deprecated"] = True
        if sunset:
            operation["x-sunset"] = sunset

    return change


def test_a_deprecation_needs_a_sunset_date_far_enough(tmp_path: Path) -> None:
    breaks, _ = _check(tmp_path, _deprecate(None))
    assert any(line.endswith("[api-deprecated-sunset-missing]") for line in breaks)
    breaks, _ = _check(tmp_path, _deprecate("2000-01-01"))
    assert any(line.endswith("[api-sunset-date-too-small]") for line in breaks)
    breaks, kept = _check(tmp_path, _deprecate("2999-01-01"))
    assert breaks == []
    assert any(line.endswith("[endpoint-deprecated-with-sunset]") for line in kept)


def test_a_deprecated_endpoint_goes_only_after_its_sunset(tmp_path: Path) -> None:
    def remove(schema: Schema) -> None:
        del schema["paths"][ROOMS]["get"]

    published = copy.deepcopy(_REFERENCE)
    _deprecate("2999-01-01")(published)
    breaks, _ = _check(tmp_path, remove, base=published)
    assert any(line.endswith("[api-removed-before-sunset]") for line in breaks)
    past = copy.deepcopy(_REFERENCE)
    _deprecate("2000-01-01")(past)
    assert _check(tmp_path, remove, base=past)[0] == []


def test_the_command_lists_the_breaks_and_says_what_to_do(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    head = tmp_path / "head.json"
    changed = copy.deepcopy(_REFERENCE)
    _remove_operation(changed)
    head.write_text(json.dumps(changed), encoding="utf-8")
    assert check_api_contract.main(["--head", str(head), "--oasdiff", str(_OASDIFF)]) == 1
    error = capsys.readouterr().err
    assert f"POST {ROOMS}" in error
    assert "/api/v2/" in error
    assert "scripts/api_contract/exceptions.txt" in error

    head.write_text(json.dumps(_REFERENCE), encoding="utf-8")
    assert check_api_contract.main(["--head", str(head), "--oasdiff", str(_OASDIFF)]) == 0
    assert "keeps the contract" in capsys.readouterr().out


def test_without_oasdiff_the_command_says_how_to_install_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "oasdiff"
    assert check_api_contract.main(["--head", str(tmp_path), "--oasdiff", str(missing)]) == 2
    assert "install-oasdiff" in capsys.readouterr().err

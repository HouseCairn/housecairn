"""Export, then restore on an empty instance: every field and every file comes back (docs/adr/0048).

The criterion "Restore" of the MVP: a home holding a row of every table is exported, erased
with everything it holds, and restored from its archive; the rows are compared field by
field, the many-to-many links set by set, and the files byte for byte.
"""

import hashlib
import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from django.db import models

from housecairn.accounts.models import User
from housecairn.homes import exports, restore, services
from housecairn.homes.models import Home, Membership, Role
from tests.data_support import archive_bytes, export_data, fill_home

pytest_plugins = ("tests.rooms_fixtures",)
pytestmark = pytest.mark.django_db


def _value(f: models.Field[Any, Any], row: models.Model) -> Any:
    if isinstance(f, models.FileField):
        stored = getattr(row, f.name)
        return Path(stored.path).read_bytes() if stored else None
    return getattr(row, f.attname)


def snapshot(home_id: Any) -> dict[str, dict[str, dict[str, Any]]]:
    """Every restored table of the home: id -> field -> value (files as their bytes)."""
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for _app, section in exports.all_sections():
        if not section.restore:
            continue
        rows: dict[str, dict[str, Any]] = {}
        for row in section.model._default_manager.filter(home_id=home_id):
            values = {f.name: _value(f, row) for f in section.fields() if f.name != "home"}
            for relation in section.many_to_many():
                values[relation.name] = sorted(
                    getattr(row, relation.name).values_list("pk", flat=True)
                )
            for spec in section.files:
                if spec.thumbnail:
                    values[spec.thumbnail + "_present"] = bool(getattr(row, spec.thumbnail))
            if section.name == "labels" and values["revoked_at"] is not None:
                # A revoked label opens nothing: its code is not exported, a new one is drawn.
                values["code"] = "revoked"
            rows[str(row.pk)] = values
        out[section.name] = rows
    return out


@pytest.fixture
def full_home(
    media_root: Path,
    alice: User,
    alice_home: Home,
    make_user: Callable[..., User],
    add_member: Callable[..., Any],
) -> tuple[Home, User]:
    member = make_user("member@example.com")
    add_member(alice_home, member, Role.MEMBER)
    fill_home(alice, member, alice_home)
    return alice_home, member


def test_every_table_of_the_home_has_rows_in_the_archive(full_home: tuple[Home, User]) -> None:
    home, _member = full_home
    data = export_data(archive_bytes(home))
    empty = sorted(s.name for _a, s in exports.all_sections() if not data[s.name])
    assert empty == []


def test_export_then_restore_gives_back_every_field_and_file(
    full_home: tuple[Home, User], alice: User
) -> None:
    home, member = full_home
    before = snapshot(home.id)
    home_row = Home.objects.values().get(pk=home.id)
    archive = archive_bytes(home)
    services.erase_home(home)
    assert snapshot(home.id) == {name: {} for name in before}

    result = restore.restore_bytes(alice, archive, match_people=True)

    assert result.home.id == home.id
    assert snapshot(home.id) == before
    assert Home.objects.values().get(pk=home.id) == home_row
    roles = dict(Membership.objects.filter(home=result.home).values_list("user__email", "role"))
    assert roles == {alice.email: Role.OWNER, member.email: Role.MEMBER}
    assert len(result.matched) == 1
    assert result.unattributed == []


def test_on_a_new_instance_people_without_an_account_are_left_unattributed(
    full_home: tuple[Home, User], alice: User
) -> None:
    home, member = full_home
    before = snapshot(home.id)
    archive = archive_bytes(home)
    services.erase_home(home)
    member.delete()

    result = restore.restore_bytes(alice, archive, match_people=True)

    after = snapshot(home.id)
    task = next(iter(after["tasks"].values()))
    assert task["assignee"] is None
    assert result.unattributed
    # Everything else is the same.
    for name, rows in before.items():
        assert set(rows) == set(after[name]), name


def test_from_the_web_only_the_person_restoring_is_matched(
    full_home: tuple[Home, User], alice: User
) -> None:
    home, member = full_home
    archive = archive_bytes(home)
    services.erase_home(home)

    result = restore.restore_bytes(alice, archive)

    assert list(Membership.objects.filter(home=result.home).values_list("user", flat=True)) == [
        alice.pk
    ]
    task = next(iter(snapshot(home.id)["tasks"].values()))
    assert task["assignee"] is None
    assert member.memberships.count() == 0


def _without_second_factor_rule(data: bytes) -> bytes:
    """The archive as a release of before the rule made it: no `requires_second_factor`."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    homes = json.loads(files["data/homes.json"])
    del homes["home"]["requires_second_factor"]
    files["data/homes.json"] = json.dumps(homes).encode()
    manifest = json.loads(files["manifest.json"])
    manifest["entries"]["data/homes.json"] = {
        "sha256": hashlib.sha256(files["data/homes.json"]).hexdigest(),
        "size": len(files["data/homes.json"]),
    }
    files["manifest.json"] = json.dumps(manifest).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return out.getvalue()


def test_the_sign_in_rules_of_the_home_come_back(alice: User, alice_home: Home) -> None:
    """The provider and the second factor a home requires are both in its archive."""
    Home.objects.filter(pk=alice_home.pk).update(
        required_provider="example", requires_second_factor=True
    )
    home = Home.objects.get(pk=alice_home.pk)
    archive = archive_bytes(home)
    assert export_data(archive)["home"]["requires_second_factor"] is True
    services.erase_home(home)

    result = restore.restore_bytes(alice, archive)

    assert result.home.id == home.id
    restored = Home.objects.get(pk=home.id)
    assert restored.required_provider == "example"
    assert restored.requires_second_factor is True


def test_an_archive_without_the_second_factor_rule_requires_none(
    alice: User, alice_home: Home
) -> None:
    Home.objects.filter(pk=alice_home.pk).update(requires_second_factor=True)
    archive = _without_second_factor_rule(archive_bytes(Home.objects.get(pk=alice_home.pk)))
    services.erase_home(alice_home)

    restore.restore_bytes(alice, archive)

    assert Home.objects.get(pk=alice_home.pk).requires_second_factor is False


def test_no_secret_of_a_person_or_of_the_instance_is_in_the_archive(
    full_home: tuple[Home, User], alice: User
) -> None:
    """Tokens (and their digests), invitation and feed secrets, channel addresses, the
    password digests and the setup code are nowhere in the archive, files included."""
    from housecairn.accounts import setup
    from housecairn.apitokens import services as token_services
    from housecairn.apitokens.models import ApiToken
    from housecairn.calendar.models import Feed
    from housecairn.homes.models import Invitation
    from housecairn.notifications.models import Channel

    home, member = full_home
    _token, raw = token_services.issue_token(alice, name="ha", scopes=["read"], homes=[home])
    Channel.objects.create(
        user=alice,
        name="Phone",
        url="ntfy://secret-topic-9f3a@example.com/x",
        scheme="ntfy",
        service="ntfy",
    )
    secrets = [raw, "secret-topic-9f3a", alice.password, member.password]
    secrets += list(ApiToken.objects.values_list("digest", flat=True))
    secrets += list(Invitation.objects.values_list("digest", flat=True))
    secrets += list(Feed.objects.values_list("digest", flat=True))
    from housecairn.accounts.models import SetupCode

    issued = setup.issue_code()
    if issued:
        secrets.append(issued)
    secrets += list(SetupCode.objects.values_list("digest", flat=True))
    blob = archive_bytes(home)
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        everything = b"".join(archive.read(n) for n in archive.namelist())
    for secret in secrets:
        assert secret
        assert secret.encode() not in everything, secret[:6]

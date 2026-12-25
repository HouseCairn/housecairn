"""The TOTP secrets and the recovery code seeds are encrypted at rest (docs/adr/0101).

ASVS 5.0 V6.5.2: the secret a recovery code or an authenticator code is checked against is
kept encrypted in the database, with a key of its own derived from `SECRET_KEY`. These
tests cover what django-allauth passes through the adapter, the data migration of the
values stored before, the rotation of the key, and the places the secrets must not reach.
"""

import importlib
import io
import logging
import time
import zipfile
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from allauth.account.internal.userkit import user_id_to_str
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    generate_totp_secret,
    hotp_value,
)
from django.contrib import admin
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, override_settings
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent
from housecairn.homes import exports
from housecairn.homes.models import Home
from housecairn.instance import crypto
from tests.conftest import PASSWORD

pytestmark = pytest.mark.django_db

MIGRATION = importlib.import_module(
    "housecairn.accounts.migrations.0008_encrypt_authenticator_secrets"
)
ACCOUNT_LOGIN = reverse("account_login")
OLD_KEY = "former-key-" + "o" * 40
NEW_KEY = "current-key-" + "n" * 40


def code_at(secret: str, moment: float) -> str:
    return format_hotp_value(hotp_value(secret, int(moment) // 30))


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


def stored(authenticator: Authenticator) -> dict[str, Any]:
    authenticator.refresh_from_db()
    return dict(authenticator.data)


def sign_in(user: User, code: str) -> Client | None:
    """Password, then `code`, in a new browser; the client if a session opened."""
    client = Client()
    password = client.post(ACCOUNT_LOGIN, {"login": user.email, "password": PASSWORD})
    assert password["Location"].startswith(reverse("mfa_authenticate"))
    response = client.post(reverse("mfa_authenticate"), {"code": code})
    assert response.status_code in (200, 302)
    return client if "_auth_user_id" in client.session else None


@pytest.fixture
def totp(alice: User) -> tuple[Authenticator, str]:
    secret = generate_totp_secret()
    return TOTP.activate(alice, secret).instance, secret


@pytest.fixture
def recovery(alice: User, totp: tuple[Authenticator, str]) -> RecoveryCodes:
    return RecoveryCodes.activate(alice)


class TestStoredEncrypted:
    def test_the_totp_secret_is_stored_sealed(self, totp: tuple[Authenticator, str]) -> None:
        authenticator, secret = totp
        value = stored(authenticator)["secret"]
        assert value.startswith(crypto.AUTHENTICATORS.prefix)
        assert secret not in value

    def test_the_recovery_seed_is_stored_sealed(self, recovery: RecoveryCodes) -> None:
        value = stored(recovery.instance)["seed"]
        assert value.startswith(crypto.AUTHENTICATORS.prefix)
        seed = crypto.AUTHENTICATORS.decrypt(value)
        assert len(seed) == 80
        assert seed not in value

    def test_the_value_is_unreadable_without_the_key(self, recovery: RecoveryCodes) -> None:
        value = stored(recovery.instance)["seed"]
        with (
            override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[]),
            pytest.raises(crypto.SecretUnreadableError),
        ):
            crypto.AUTHENTICATORS.decrypt(value)

    def test_the_key_is_not_the_one_of_the_other_secrets(self, recovery: RecoveryCodes) -> None:
        """Same `SECRET_KEY`, another HKDF context: the settings key opens none of them."""
        token = stored(recovery.instance)["seed"].removeprefix(crypto.AUTHENTICATORS.prefix)
        with pytest.raises(crypto.SecretUnreadableError):
            crypto.decrypt(crypto.PREFIX + token)
        sealed = crypto.encrypt("smtp-password").removeprefix(crypto.PREFIX)
        with pytest.raises(crypto.SecretUnreadableError):
            crypto.AUTHENTICATORS.decrypt(crypto.AUTHENTICATORS.prefix + sealed)

    def test_a_value_in_the_clear_is_refused(self) -> None:
        """Never read as it is: the adapter does not check a code against a stored guess."""
        with pytest.raises(crypto.SecretUnreadableError):
            crypto.AUTHENTICATORS.decrypt(generate_totp_secret())

    @pytest.mark.parametrize(
        ("decrypt", "prefix"),
        [
            pytest.param(crypto.AUTHENTICATORS.decrypt, crypto.AUTHENTICATORS.prefix, id="mfa"),
            pytest.param(crypto.decrypt, crypto.PREFIX, id="settings"),
        ],
    )
    def test_a_token_that_is_not_ascii_is_unreadable(
        self, decrypt: Callable[[str], str], prefix: str
    ) -> None:
        """A damaged value fails as unreadable, not with an encoding error."""
        with pytest.raises(crypto.SecretUnreadableError):
            decrypt(prefix + "\u00e9")


class TestRecoveryCodes:
    def test_a_code_signs_in_once_and_is_refused_the_second_time(
        self, alice: User, recovery: RecoveryCodes
    ) -> None:
        codes = recovery.generate_codes()
        assert len(codes) == 10
        assert sign_in(alice, codes[0]) is not None
        assert sign_in(alice, codes[0]) is None
        assert sign_in(alice, codes[1]) is not None

    def test_the_unused_codes_leave_out_the_used_one(
        self, alice: User, recovery: RecoveryCodes
    ) -> None:
        codes = recovery.generate_codes()
        assert sign_in(alice, codes[0]) is not None
        recovery.instance.refresh_from_db()
        assert recovery.instance.wrap().get_unused_codes() == codes[1:]


class TestTotp:
    def test_a_code_of_the_app_signs_in_once(
        self, alice: User, totp: tuple[Authenticator, str]
    ) -> None:
        _, secret = totp

        code = code_at(secret, time.time())
        assert sign_in(alice, code) is not None
        assert sign_in(alice, code) is None

    def test_a_secret_sealed_with_a_lost_key_refuses_the_code_without_an_error(
        self, alice: User, totp: tuple[Authenticator, str]
    ) -> None:

        _, secret = totp
        with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[]):
            assert sign_in(alice, code_at(secret, time.time())) is None


class TestUnreadableRecoveryCodes:
    """Codes sealed with a key the instance lost: the screens lead to new ones, no error."""

    @pytest.fixture
    def browser(self, alice: User, totp: tuple[Authenticator, str]) -> Client:
        with override_settings(SECRET_KEY=OLD_KEY, SECRET_KEY_FALLBACKS=[]):
            RecoveryCodes.activate(alice)
        browser = Client()
        browser.force_login(alice)
        session = browser.session  # confirmed just now, as allauth's reauthentication records it
        session["account_authentication_methods"] = [
            {"method": "password", "at": time.time(), "reauthenticated": True}
        ]
        session["account_authentication_methods_user"] = user_id_to_str(alice)
        session.save()
        return browser

    def test_the_page_of_the_second_factors_opens(self, browser: Client) -> None:
        response = browser.get(reverse("mfa_index"))
        assert response.status_code == 200
        assert reverse("mfa_generate_recovery_codes") in response.content.decode()

    @pytest.mark.parametrize("name", ["mfa_view_recovery_codes", "mfa_download_recovery_codes"])
    def test_the_codes_lead_to_new_ones(self, browser: Client, name: str) -> None:
        response = browser.get(reverse(name), follow=True)
        assert response.redirect_chain == [(reverse("mfa_generate_recovery_codes"), 302)]
        assert "no longer work" in response.content.decode()

    def test_new_codes_replace_them(self, browser: Client, alice: User) -> None:
        assert browser.get(reverse("mfa_generate_recovery_codes")).status_code == 200
        response = browser.post(reverse("mfa_generate_recovery_codes"))
        assert response.status_code == 302
        codes = Authenticator.objects.get(user=alice, type="recovery_codes").wrap()
        assert len(codes.get_unused_codes()) == 10
        assert browser.get(reverse("mfa_view_recovery_codes")).status_code == 200


class TestRotation:
    def test_a_secret_sealed_with_the_former_key_still_works(self, alice: User) -> None:

        secret = generate_totp_secret()
        with override_settings(SECRET_KEY=OLD_KEY, SECRET_KEY_FALLBACKS=[]):
            TOTP.activate(alice, secret)
            codes = RecoveryCodes.activate(alice).generate_codes()
        with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[OLD_KEY]):
            assert sign_in(alice, code_at(secret, time.time())) is not None
            assert sign_in(alice, codes[0]) is not None
            # What is sealed now is sealed with the new key: it stays readable without the old.
            fresh = crypto.AUTHENTICATORS.encrypt("x")
        with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[]):
            assert crypto.AUTHENTICATORS.decrypt(fresh) == "x"


class TestMigrationFunctions:
    def test_seal_is_idempotent(self) -> None:
        once = MIGRATION.seal("ABCDEF234567")
        assert once.startswith(crypto.AUTHENTICATORS.prefix)
        assert MIGRATION.seal(once) == once
        assert MIGRATION.unseal(once) == "ABCDEF234567"
        assert MIGRATION.unseal("ABCDEF234567") == "ABCDEF234567"

    def test_unseal_stops_on_a_value_no_key_opens(self) -> None:
        with override_settings(SECRET_KEY=OLD_KEY, SECRET_KEY_FALLBACKS=[]):
            sealed = MIGRATION.seal("ABCDEF234567")
        with pytest.raises(RuntimeError, match="SECRET_KEY_FALLBACKS"):
            MIGRATION.unseal(sealed)


@pytest.mark.django_db(transaction=True)
def test_the_migration_seals_the_values_in_the_clear_and_undoes_it() -> None:
    plain_secret = generate_totp_secret()
    plain_seed = "ab" * 40
    try:
        call_command("migrate", "accounts", "0007_totp_step", verbosity=0)
        executor = MigrationExecutor(connection)
        apps = executor.loader.project_state(
            [("accounts", "0007_totp_step"), ("mfa", "0003_authenticator_type_uniq")]
        ).apps
        user = apps.get_model("accounts", "User").objects.create(email="old@example.com")
        model = apps.get_model("mfa", "Authenticator")
        totp = model.objects.create(user=user, type="totp", data={"secret": plain_secret})
        codes = model.objects.create(
            user=user,
            type="recovery_codes",
            data={"seed": plain_seed, "used_mask": 5, "migrated_codes": ["12345678"]},
        )
        passkey = model.objects.create(user=user, type="webauthn", data={"name": "Key"})

        call_command("migrate", "accounts", "0008", verbosity=0)
        totp.refresh_from_db()
        codes.refresh_from_db()
        passkey.refresh_from_db()
        sealed_secret = totp.data["secret"]
        assert crypto.AUTHENTICATORS.is_sealed(sealed_secret)
        assert crypto.AUTHENTICATORS.decrypt(sealed_secret) == plain_secret
        assert crypto.AUTHENTICATORS.decrypt(codes.data["seed"]) == plain_seed
        assert [crypto.AUTHENTICATORS.decrypt(c) for c in codes.data["migrated_codes"]] == [
            "12345678"
        ]
        assert codes.data["used_mask"] == 5
        assert passkey.data == {"name": "Key"}

        # Run again: nothing sealed twice.
        MIGRATION.encrypt_secrets(apps, None)
        totp.refresh_from_db()
        assert totp.data["secret"] == sealed_secret

        call_command("migrate", "accounts", "0007_totp_step", verbosity=0)
        totp.refresh_from_db()
        codes.refresh_from_db()
        assert totp.data == {"secret": plain_secret}
        assert codes.data == {"seed": plain_seed, "used_mask": 5, "migrated_codes": ["12345678"]}
    finally:
        call_command("migrate", verbosity=0)


class TestNotShown:
    def test_the_export_of_a_home_holds_no_authenticator(
        self, alice: User, alice_home: Home, recovery: RecoveryCodes
    ) -> None:
        secret_values = [
            stored(a)["secret" if a.type == "totp" else "seed"]
            for a in Authenticator.objects.filter(user=alice)
        ]
        clear_values = [crypto.AUTHENTICATORS.decrypt(v) for v in secret_values]
        archive, _ = exports.export_home(alice, alice_home)
        with zipfile.ZipFile(io.BytesIO(archive.read())) as zipped:
            content = b"".join(zipped.read(name) for name in zipped.namelist()).decode()
        assert "authenticator" not in content.lower()
        for value in [*secret_values, *clear_values]:
            assert value not in content

    def test_the_administration_site_does_not_register_the_authenticators(self) -> None:
        assert Authenticator not in admin.site._registry

    def test_the_logs_and_the_audit_log_never_hold_the_secret(
        self,
        alice: User,
        totp: tuple[Authenticator, str],
        recovery: RecoveryCodes,
        caplog: pytest.LogCaptureFixture,
    ) -> None:

        _, secret = totp
        seed = crypto.AUTHENTICATORS.decrypt(stored(recovery.instance)["seed"])
        caplog.set_level(logging.DEBUG)
        sign_in(alice, "000000")
        sign_in(alice, code_at(secret, time.time()))
        logged = caplog.text + "".join(repr(e.__dict__) for e in AuditEvent.objects.all())
        assert secret not in logged
        assert seed not in logged

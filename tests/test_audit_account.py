"""The log of an account: sign-ins, second factor, passkeys, password (docs/adr/0097).

Each event runs through the screen or the flow of allauth that a person uses, so that the
entry is written by the signal the real code sends. A passkey cannot be made without a
browser: its sign-in, addition and removal are driven through allauth's flows instead.
"""

import datetime
import json
from collections.abc import Callable, Iterator
from typing import Any
from unittest import mock

import pytest
from allauth.account.forms import default_token_generator
from allauth.account.internal.flows.login import record_authentication
from allauth.account.utils import user_pk_to_url_str
from allauth.mfa import signals as mfa_signals
from allauth.mfa.base.internal.flows import delete_and_cleanup
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    generate_totp_secret,
    hotp_value,
    yield_hotp_counters_from_time,
)
from django.contrib.auth import authenticate, login
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import translation

from housecairn.accounts import services as account_services
from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent, Scope
from housecairn.instance import ratelimits
from tests.conftest import PASSWORD
from tests.test_back_links_more import back_links

pytestmark = pytest.mark.django_db

LOGIN = reverse("account_login")
TYPED = "nobody-has-this@example.com"


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


def log(user: User) -> list[tuple[str, dict[str, Any]]]:
    rows = AuditEvent.objects.filter(scope=Scope.ACCOUNT, target_user=user)
    return [(e.action, e.detail) for e in rows.order_by("created_at", "id")]


def actions(user: User) -> list[str]:
    return [action for action, _ in log(user)]


def sign_in(client: Client, user: User, password: str = PASSWORD) -> Any:
    return client.post(LOGIN, {"login": user.email, "password": password})


def with_totp(user: User) -> str:
    secret = generate_totp_secret()
    TOTP.activate(user, secret)
    return secret


def current_code(secret: str) -> str:
    counters = list(yield_hotp_counters_from_time())
    return format_hotp_value(hotp_value(secret, counters[len(counters) // 2]))


def everything_stored() -> str:
    """Every column of every entry, as text: what the log could ever show."""
    rows = AuditEvent.objects.values("scope", "action", "detail", "home_id")
    return json.dumps(list(rows), default=str)


def browser_request(user: User | None = None) -> Any:
    request = RequestFactory().post("/")
    request.session = SessionStore()
    request.user = user
    return request


class TestSignIn:
    def test_a_password_sign_in_is_recorded(self, client: Client, alice: User) -> None:
        assert sign_in(client, alice).status_code == 302
        assert log(alice) == [("signin.password", {})]
        entry = AuditEvent.objects.get(scope=Scope.ACCOUNT)
        assert entry.actor == alice
        assert entry.home_id is None
        assert entry.label == "Signed in with the password"

    def test_a_second_factor_is_named(self, client: Client, alice: User, settings: Any) -> None:
        settings.MFA_TOTP_TOLERANCE = 1
        secret = with_totp(alice)
        sign_in(client, alice)
        assert log(alice) == [], "the password alone does not sign in"
        client.post(reverse("mfa_authenticate"), {"code": current_code(secret)})
        assert log(alice) == [("signin.password", {"kind": "totp"})]
        [entry] = AuditEvent.objects.filter(scope=Scope.ACCOUNT)
        assert entry.label == "Signed in with the password and the authenticator app"
        with translation.override("fr"):
            assert (
                entry.label == "Connexion avec le mot de passe et l'application d'authentification"
            )

    def test_a_passkey_sign_in_is_recorded(self, alice: User) -> None:
        passkey = Authenticator.objects.create(user=alice, type="webauthn", data={})
        request = browser_request()
        record_authentication(
            request, alice, "mfa", id=passkey.pk, type="webauthn", passwordless=True
        )
        login(request, alice, backend="django.contrib.auth.backends.ModelBackend")
        assert log(alice) == [("signin.passkey", {})]

    def test_a_sign_in_through_a_provider_names_it_and_no_identifier(self, alice: User) -> None:
        request = browser_request()
        record_authentication(
            request, alice, "socialaccount", provider="company", uid="sub-secret-42"
        )
        login(request, alice, backend="django.contrib.auth.backends.ModelBackend")
        assert log(alice) == [("signin.sso", {"provider": "company"})]
        assert "sub-secret-42" not in everything_stored()

    def test_a_sign_in_without_a_step_is_a_plain_sign_in(self, alice: User) -> None:
        # The setup and invitation screens sign the new account in themselves.
        login(browser_request(), alice, backend="django.contrib.auth.backends.ModelBackend")
        assert log(alice) == [("signin.other", {})]

    def test_signing_out_is_recorded(self, client: Client, alice: User) -> None:
        sign_in(client, alice)
        client.post(reverse("account_logout"))
        assert actions(alice) == ["signin.password", "signout"]


class TestRefusedSignIn:
    def test_a_wrong_password_goes_to_the_account_without_a_value(
        self, client: Client, alice: User
    ) -> None:
        assert sign_in(client, alice, "wrong-password-123").status_code == 200
        assert log(alice) == [("signin.failed", {"count": 1})]
        entry = AuditEvent.objects.get(scope=Scope.ACCOUNT)
        assert entry.actor is None
        assert entry.label == "1 failed sign-in: wrong password"
        assert "wrong-password-123" not in everything_stored()

    def test_an_unknown_address_is_a_count_without_the_address(
        self, client: Client, alice: User
    ) -> None:
        for _ in range(3):
            client.post(LOGIN, {"login": TYPED, "password": "anything-at-all"})
        assert AuditEvent.objects.filter(scope=Scope.ACCOUNT).count() == 0
        [entry] = AuditEvent.objects.filter(scope=Scope.INSTANCE).exclude(action="account.created")
        assert (entry.action, entry.detail, entry.actor, entry.target_user) == (
            "signin.failed_unknown",
            {"count": 3},
            None,
            None,
        )
        stored = everything_stored()
        assert TYPED not in stored
        assert "nobody-has-this" not in stored
        assert "anything-at-all" not in stored

    def test_the_rate_limit_does_not_flood_the_log(self, client: Client, alice: User) -> None:
        # The limit by account of allauth (`login_failed`, 5 in 300 s by default).
        limit = int(ratelimits.rates()["login_failed"].split(",")[1].split("/")[0])
        pages = [sign_in(client, alice, f"wrong-{n}").text for n in range(limit + 7)]
        assert all("Too many failed login attempts" in page for page in pages[limit:])
        # One entry for the hour, counting the passwords checked; the attempts the limit
        # stops before the check are not counted.
        assert log(alice) == [("signin.failed", {"count": limit})]

    def test_a_wrong_code_of_the_second_factor_is_recorded(
        self, client: Client, alice: User
    ) -> None:
        with_totp(alice)
        sign_in(client, alice)
        client.post(reverse("mfa_authenticate"), {"code": "000000"})
        assert log(alice) == [("signin.code_failed", {"kind": "totp", "count": 1})]
        assert "000000" not in everything_stored()


class TestRefusedSignInsByTheHour:
    """Whoever knows an address can make its sign-ins fail: one row per hour, a count."""

    HOUR = datetime.datetime(2026, 11, 28, 14, 0, tzinfo=datetime.UTC)

    def fail(self, user: User, times: int, at: datetime.datetime) -> None:
        # Through Django's own check of the password, as the sign-in page does it; the
        # page itself stops after a few (see TestRefusedSignIn), not the count.
        with mock.patch("django.utils.timezone.now", return_value=at):
            for n in range(times):
                assert authenticate(email=user.email, password=f"wrong-{n}") is None

    def wrong_code(self, user: User, kind: str, at: datetime.datetime) -> None:
        factor = Authenticator(user=user, type=kind)
        with mock.patch("django.utils.timezone.now", return_value=at):
            mfa_signals.authentication_failed.send(
                sender=Authenticator,
                request=None,
                user=user,
                authenticator=factor,
                reauthentication=False,
            )

    def test_300_failures_in_an_hour_are_one_entry(self, alice: User, bob: User) -> None:
        self.fail(alice, 300, self.HOUR + datetime.timedelta(minutes=5))
        self.fail(alice, 1, self.HOUR + datetime.timedelta(minutes=59, seconds=59))
        [entry] = AuditEvent.objects.filter(scope=Scope.ACCOUNT, target_user=alice)
        assert (entry.action, entry.detail, entry.actor) == ("signin.failed", {"count": 301}, None)
        assert entry.created_at == self.HOUR + datetime.timedelta(minutes=5)
        assert entry.label == "301 failed sign-ins: wrong password"
        with translation.override("fr"):
            assert entry.label == "301 connexions refusées : mot de passe erroné"
        assert log(bob) == []
        assert not (
            AuditEvent.objects.exclude(scope=Scope.ACCOUNT)
            .exclude(action="account.created")
            .exists()
        )
        stored = everything_stored()
        assert "wrong-0" not in stored
        assert alice.email not in stored

    def test_two_hours_are_two_entries(self, alice: User) -> None:
        self.fail(alice, 3, self.HOUR + datetime.timedelta(minutes=10))
        self.fail(alice, 2, self.HOUR + datetime.timedelta(hours=1, minutes=1))
        assert log(alice) == [("signin.failed", {"count": 3}), ("signin.failed", {"count": 2})]

    def test_each_account_has_its_own_count(self, alice: User, bob: User) -> None:
        self.fail(alice, 4, self.HOUR)
        self.fail(bob, 1, self.HOUR)
        assert log(alice) == [("signin.failed", {"count": 4})]
        assert log(bob) == [("signin.failed", {"count": 1})]

    def test_wrong_codes_are_counted_by_kind(self, alice: User) -> None:
        for minute in range(3):
            self.wrong_code(alice, "totp", self.HOUR + datetime.timedelta(minutes=minute))
        self.wrong_code(alice, "recovery_codes", self.HOUR + datetime.timedelta(minutes=30))
        self.wrong_code(alice, "totp", self.HOUR + datetime.timedelta(hours=1))
        assert log(alice) == [
            ("signin.code_failed", {"kind": "totp", "count": 3}),
            ("signin.code_failed", {"kind": "recovery_codes", "count": 1}),
            ("signin.code_failed", {"kind": "totp", "count": 1}),
        ]
        entry = AuditEvent.objects.filter(target_user=alice).order_by("created_at", "id")[0]
        assert entry.label == "3 failed sign-ins: wrong second-factor code"
        with translation.override("fr"):
            assert entry.label == "3 connexions refusées : code du second facteur erroné"

    def test_a_password_and_a_code_are_two_entries_of_the_hour(self, alice: User) -> None:
        self.fail(alice, 2, self.HOUR)
        self.wrong_code(alice, "totp", self.HOUR)
        assert sorted(actions(alice)) == ["signin.code_failed", "signin.failed"]

    def test_the_screen_shows_the_number(self, client: Client, alice: User) -> None:
        self.fail(alice, 12, self.HOUR)
        client.force_login(alice)
        page = client.get(reverse("account_activity"))
        assert "12 failed sign-ins: wrong password" in page.text


class TestSecondFactorAndPasskeys:
    @pytest.fixture
    def signed_in(self, client: Client, alice: User) -> Client:
        sign_in(client, alice)
        AuditEvent.objects.all().delete()
        return client

    def test_the_authenticator_app_added_and_removed(
        self,
        signed_in: Client,
        alice: User,
        settings: Any,
        django_capture_on_commit_callbacks: Callable[..., Any],
    ) -> None:
        settings.MFA_TOTP_TOLERANCE = 1
        # A change of the second factor asks for the password again: no sign-in of its own.
        again = signed_in.get(reverse("mfa_activate_totp"))
        signed_in.post(again["Location"], {"password": PASSWORD})
        signed_in.get(reverse("mfa_activate_totp"))
        secret = signed_in.session["mfa.totp.secret"]
        # allauth announces the new factors once the transaction is committed.
        with django_capture_on_commit_callbacks(execute=True):
            signed_in.post(reverse("mfa_activate_totp"), {"code": current_code(secret)})
        assert actions(alice) == ["mfa.totp_added", "mfa.recovery_codes_created"]
        with django_capture_on_commit_callbacks(execute=True):
            signed_in.post(reverse("mfa_generate_recovery_codes"))
        assert actions(alice)[-1] == "mfa.recovery_codes_regenerated"
        with django_capture_on_commit_callbacks(execute=True):
            signed_in.post(reverse("mfa_deactivate_totp"))
        assert actions(alice)[-2:] == ["mfa.totp_removed", "mfa.recovery_codes_removed"]
        stored = everything_stored()
        assert secret not in stored

    def test_a_passkey_added_and_removed(self, alice: User) -> None:
        passkey = Authenticator.objects.create(user=alice, type="webauthn", data={})
        request = browser_request(alice)
        mfa_signals.authenticator_added.send(
            sender=Authenticator, request=request, user=alice, authenticator=passkey
        )
        delete_and_cleanup(request, passkey)
        assert actions(alice) == ["passkey.added", "passkey.removed"]


class TestPassword:
    def test_a_changed_password(self, client: Client, alice: User) -> None:
        sign_in(client, alice)
        new = "another-long-passphrase-1"
        client.post(
            reverse("account_change_password"),
            {"oldpassword": PASSWORD, "password1": new, "password2": new},
        )
        assert actions(alice)[-1] == "password.changed"
        assert new not in everything_stored()
        assert PASSWORD not in everything_stored()

    def test_a_password_set_where_there_was_none(self, make_user: Callable[..., User]) -> None:
        user = make_user("sso@example.com")
        user.set_unusable_password()
        user.save()
        client = Client()
        client.force_login(user)
        new = "a-first-long-passphrase-1"
        client.post(reverse("account_set_password"), {"password1": new, "password2": new})
        assert actions(user)[-1] == "password.set"

    def test_a_password_reset_from_the_link(self, client: Client, alice: User) -> None:
        key = f"{user_pk_to_url_str(alice)}-{default_token_generator.make_token(alice)}"
        url = reverse("account_reset_password_from_key", kwargs={"uidb36": "x", "key": "y"})
        url = url.replace("x-y", key)
        form = client.get(url)
        assert form.status_code == 302
        new = "a-reset-long-passphrase-1"
        client.post(form["Location"], {"password1": new, "password2": new})
        assert actions(alice) == ["password.reset"]


class TestWhoReadsIt:
    def test_the_person_reads_their_own_log_only(
        self, client: Client, alice: User, bob: User
    ) -> None:
        sign_in(Client(), bob, "wrong-for-bob-1")
        sign_in(client, alice)
        page = client.get(reverse("account_activity"))
        assert page.status_code == 200
        assert "Signed in with the password" in page.text
        assert "wrong password" not in page.text
        assert bob.email not in page.text

    def test_signed_out_it_leads_to_the_sign_in(self) -> None:
        page = Client().get(reverse("account_activity"))
        assert page.status_code == 302
        assert page["Location"].startswith(LOGIN)

    def test_the_security_page_leads_to_it_and_it_back(self, client: Client, alice: User) -> None:
        client.force_login(alice)
        assert reverse("account_activity") in client.get(reverse("more-security")).text
        html = client.get(reverse("account_activity")).text
        assert back_links(html) == [(reverse("more-security"), "Security and sign-in", False)]

    def test_the_instance_log_holds_no_account_entry(
        self, client: Client, make_user: Callable[..., User], alice: User
    ) -> None:
        admin = make_user("admin@example.com", is_staff=True, is_superuser=True)
        sign_in(Client(), alice)
        sign_in(Client(), alice, "wrong-password-123")
        client.force_login(admin)
        page = client.get(reverse("instance:audit"))
        assert page.status_code == 200
        assert "Signed in" not in page.text
        assert "wrong password" not in page.text

    def test_the_log_goes_with_the_account(self, client: Client, alice: User, bob: User) -> None:
        sign_in(client, alice)
        sign_in(Client(), bob)
        account_services.delete_account(alice)
        assert not AuditEvent.objects.filter(scope=Scope.ACCOUNT, target_user__isnull=True)
        assert actions(bob) == ["signin.password"]
        assert AuditEvent.objects.filter(action="account.deleted").exists()

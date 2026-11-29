"""A code of the authenticator app opens one sign-in only (docs/adr/0098, ASVS 5.0 V6.5.1).

django-allauth marks a used code in the cache, and the default cache is the memory of one
process: with two web processes, a code used on one was accepted again on the other for the
rest of its 30 seconds. The step of each accepted code is now kept in the database.
"""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from allauth.mfa.totp.internal import auth as totp_auth
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    generate_totp_secret,
    hotp_value,
)
from django.core.cache import cache
from django.core.cache.backends.locmem import LocMemCache
from django.test import Client
from django.urls import reverse

from housecairn.accounts import second_factor
from housecairn.accounts.models import TotpStep, User
from tests.conftest import PASSWORD

pytestmark = pytest.mark.django_db

ACCOUNT_LOGIN = reverse("account_login")
PERIOD = 30
NOW = 1_800_000_000.0  # a fixed moment, well inside one step


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """The time django-allauth reads for the steps of the codes, set by the test."""
    now = SimpleNamespace(value=NOW)
    monkeypatch.setattr(totp_auth, "time", SimpleNamespace(time=lambda: now.value))
    return now


def code_at(secret: str, moment: float) -> str:
    return format_hotp_value(hotp_value(secret, int(moment) // PERIOD))


def new_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """Another web process: a cache of its own, empty, as the default cache is."""
    monkeypatch.setattr(totp_auth, "cache", LocMemCache(f"process-{id(object())}", {}))


def sign_in(user: User, code: str) -> bool:
    """Password, then the code of the app, in a new browser; whether a session opened."""
    client = Client()
    password = client.post(ACCOUNT_LOGIN, {"login": user.email, "password": PASSWORD})
    assert password["Location"].startswith(reverse("mfa_authenticate"))
    client.post(reverse("mfa_authenticate"), {"code": code})
    return "_auth_user_id" in client.session


@pytest.fixture
def secret(alice: User) -> str:
    made = generate_totp_secret()
    TOTP.activate(alice, made)
    return made


class TestSignIn:
    def test_a_code_used_once_is_refused_by_another_process(
        self, alice: User, secret: str, clock: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        code = code_at(secret, clock.value)
        new_process(monkeypatch)
        assert sign_in(alice, code)
        new_process(monkeypatch)
        assert not sign_in(alice, code)

    def test_the_code_of_the_next_step_is_accepted(
        self, alice: User, secret: str, clock: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert sign_in(alice, code_at(secret, clock.value))
        clock.value += PERIOD
        new_process(monkeypatch)
        assert sign_in(alice, code_at(secret, clock.value))

    def test_an_earlier_step_is_refused_after_a_later_one(
        self,
        alice: User,
        secret: str,
        clock: Any,
        monkeypatch: pytest.MonkeyPatch,
        settings: Any,
    ) -> None:
        settings.MFA_TOTP_TOLERANCE = 1
        earlier = code_at(secret, clock.value - PERIOD)
        assert sign_in(alice, code_at(secret, clock.value))
        new_process(monkeypatch)
        assert not sign_in(alice, earlier)

    def test_a_replayed_code_does_not_clear_the_failed_tries(
        self,
        alice: User,
        secret: str,
        clock: Any,
        monkeypatch: pytest.MonkeyPatch,
        settings: Any,
    ) -> None:
        """Two tries allowed: a wrong code and a replayed one use both, the next is refused.

        Had the replay cleared the count, the fresh code of the next step would open a session.
        """
        settings.ACCOUNT_RATE_LIMITS = {"login_failed": "2/300s/key"}
        used = code_at(secret, clock.value)
        assert sign_in(alice, used)
        client = Client()
        client.post(ACCOUNT_LOGIN, {"login": alice.email, "password": PASSWORD})
        wrong = f"{(int(used) + 1) % 1_000_000:06d}"
        client.post(reverse("mfa_authenticate"), {"code": wrong})
        new_process(monkeypatch)
        client.post(reverse("mfa_authenticate"), {"code": used})
        clock.value += PERIOD
        new_process(monkeypatch)
        client.post(reverse("mfa_authenticate"), {"code": code_at(secret, clock.value)})
        assert "_auth_user_id" not in client.session

    def test_the_code_itself_is_never_stored(self, alice: User, secret: str, clock: Any) -> None:
        code = code_at(secret, clock.value)
        assert sign_in(alice, code)
        kept = TotpStep.objects.get(user=alice)
        assert kept.step == int(clock.value) // PERIOD
        assert code not in str(kept.step)


class TestActivation:
    def test_the_code_that_turned_the_app_on_signs_in_no_one(
        self, alice: User, clock: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        made = generate_totp_secret()
        second_factor.note_activation(alice, made, code_at(made, clock.value))
        TOTP.activate(alice, made)
        new_process(monkeypatch)
        assert not sign_in(alice, code_at(made, clock.value))


class TestStep:
    def test_two_writers_of_one_step_one_wins(self, alice: User) -> None:
        assert second_factor.use_step(alice.pk, 10)
        assert not second_factor.use_step(alice.pk, 10)
        assert not second_factor.use_step(alice.pk, 9)
        assert second_factor.use_step(alice.pk, 11)

    def test_each_account_has_its_own_steps(self, alice: User, bob: User) -> None:
        assert second_factor.use_step(alice.pk, 10)
        assert second_factor.use_step(bob.pk, 10)

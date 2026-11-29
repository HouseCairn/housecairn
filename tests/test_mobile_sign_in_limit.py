"""The absolute limit of a phone's sign-in: 90 days from the consent, rotation or not
(docs/adr/0100, ASVS 5.0 V10.4.8)."""

import logging
from collections.abc import Iterator
from datetime import datetime, timedelta
from unittest import mock

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from oauth2_provider.models import RefreshToken

from housecairn.accounts.models import User
from housecairn.apitokens.models import AppConnection
from housecairn.audit import labels
from housecairn.audit.models import AuditEvent, Scope
from housecairn.homes.models import Home
from tests.oauth_support import Connected, connect, refresh
from tests.test_security import _run_python

pytestmark = pytest.mark.django_db

INFO = "/api/v1/sync/info"


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    """The token endpoint counts as a sign-in (docs/adr/0042): each test starts from zero."""
    cache.clear()
    yield
    cache.clear()


class Clock:
    """`timezone.now`, moved forward by the test; the toolkit and the models read it too."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def days_after(self, start: datetime, days: float) -> None:
        self.now = start + timedelta(days=days)


@pytest.fixture
def clock() -> Iterator[Clock]:
    moving = Clock(timezone.now())
    with mock.patch("django.utils.timezone.now", moving):
        yield moving


def renew(phone: Connected) -> int:
    """One refresh, as the phone does it; the new tokens replace the old ones."""
    cache.clear()  # a refresh counts as a sign-in: days of them would meet the rate limit
    answer = refresh(Client(), phone.refresh)
    if answer.status_code == 200:
        body = answer.json()
        phone.access, phone.refresh = body["access_token"], body["refresh_token"]
    status: int = answer.status_code
    return status


def expired_entries(user: User) -> list[AuditEvent]:
    return list(AuditEvent.objects.filter(action="appconnection.expired", target_user=user))


class TestAbsoluteLimit:
    def test_daily_refreshes_work_for_89_days_and_stop_at_90(
        self, clock: Clock, alice: User, alice_home: Home
    ) -> None:
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        for day in range(1, 90):
            clock.days_after(start, day)
            assert renew(phone) == 200, f"refused on day {day}"
        clock.days_after(start, 90)
        answer = refresh(Client(), phone.refresh)
        assert answer.status_code == 400
        assert answer.json() == {"error": "invalid_grant"}
        assert answer["Content-Type"] == "application/json"
        assert answer["Cache-Control"] == "no-store"

    def test_rotation_does_not_push_the_limit_back(
        self, clock: Clock, alice: User, alice_home: Home
    ) -> None:
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        clock.days_after(start, 89.99)
        assert renew(phone) == 200
        # The refresh token is a minute old, its access token valid: the sign-in is not.
        clock.days_after(start, 90)
        assert renew(phone) == 400
        newest = RefreshToken.objects.filter(revoked__isnull=True).get()
        assert newest.created > start + timedelta(days=89)

    def test_the_toolkit_alone_would_have_accepted(
        self, clock: Clock, alice: User, alice_home: Home
    ) -> None:
        """What this limit adds: the toolkit's own expiry counts from the last rotation."""
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        clock.days_after(start, 89)
        assert renew(phone) == 200
        clock.days_after(start, 91)
        with override_settings(HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS=365):
            assert renew(phone) == 200

    def test_the_access_token_stops_at_the_limit(
        self, clock: Clock, alice: User, alice_home: Home
    ) -> None:
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        clock.days_after(start, 90 - 1 / 48)  # half an hour before
        assert renew(phone) == 200
        auth = {"HTTP_AUTHORIZATION": f"Bearer {phone.access}"}
        assert Client().get(INFO, secure=True, **auth).status_code == 200  # type: ignore[arg-type]
        clock.days_after(start, 90)
        assert Client().get(INFO, secure=True, **auth).status_code == 401  # type: ignore[arg-type]

    @override_settings(HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS=10)
    def test_the_setting_is_the_limit(self, clock: Clock, alice: User, alice_home: Home) -> None:
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        clock.days_after(start, 9.9)
        assert renew(phone) == 200
        clock.days_after(start, 10)
        assert renew(phone) == 400
        [entry] = expired_entries(alice)
        assert entry.detail["count"] == 10

    def test_another_persons_phone_is_not_touched(
        self, clock: Clock, alice: User, alice_home: Home, bob: User, bob_home: Home
    ) -> None:
        old = connect(alice, [alice_home])
        start = old.connection.created_at
        clock.days_after(start, 60)
        recent = connect(bob, [bob_home])
        clock.days_after(start, 90)
        assert renew(old) == 400
        assert renew(recent) == 200
        assert expired_entries(bob) == []
        assert AppConnection.objects.get(pk=recent.connection.pk).is_expired is False
        assert RefreshToken.objects.filter(user=bob, revoked__isnull=True).count() == 1


class TestEndOfLife:
    def test_the_connection_is_listed_as_expired(
        self, clock: Clock, client: Client, alice: User, alice_home: Home
    ) -> None:
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        client.force_login(alice)
        page = client.get(reverse("api-tokens:list")).content.decode()
        assert "Expired on" not in page
        assert reverse("api-tokens:connection-edit", args=[phone.connection.pk]) in page
        clock.days_after(start, 90)
        assert renew(phone) == 400
        client.force_login(alice)  # the browser session itself ended after 30 days
        page = client.get(reverse("api-tokens:list")).content.decode()
        assert "Expired on" in page
        # Still listed, to be revoked; there is nothing left to edit.
        assert reverse("api-tokens:connection-revoke", args=[phone.connection.pk]) in page
        assert reverse("api-tokens:connection-edit", args=[phone.connection.pk]) not in page

    def test_one_entry_in_the_log_of_the_account(
        self, clock: Clock, alice: User, alice_home: Home
    ) -> None:
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        clock.days_after(start, 90)
        for _ in range(3):
            assert renew(phone) == 400
        [entry] = expired_entries(alice)
        assert entry.scope == Scope.ACCOUNT
        assert entry.actor is None
        assert entry.detail == {"title": phone.connection.name or "Mobile app", "count": 90}
        assert "signed out 90 days after its sign-in" in labels.label(entry.action, entry.detail)
        # Expired, not revoked: a later try of the same token is no reuse.
        phone.connection.refresh_from_db()
        assert phone.connection.revoked_at is None
        assert not AuditEvent.objects.filter(action="appconnection.revoked").exists()

    def test_the_app_disconnecting_afterwards_revokes_it(
        self, clock: Clock, alice: User, alice_home: Home
    ) -> None:
        """The app revokes its old access once it signed in again: the row leaves the list."""
        phone = connect(alice, [alice_home])
        clock.days_after(phone.connection.created_at, 90)
        assert renew(phone) == 400
        answer = Client().post(
            reverse("oauth2_provider:revoke-token"),
            {"token": phone.refresh, "client_id": "housecairn-mobile"},
            secure=True,
        )
        assert answer.status_code == 200
        phone.connection.refresh_from_db()
        assert phone.connection.revoked_at is not None

    def test_no_token_is_written_to_the_logs(
        self, clock: Clock, caplog: pytest.LogCaptureFixture, alice: User, alice_home: Home
    ) -> None:
        caplog.set_level(logging.DEBUG)
        phone = connect(alice, [alice_home])
        start = phone.connection.created_at
        clock.days_after(start, 89)
        assert renew(phone) == 200
        seen = [phone.access, phone.refresh]
        clock.days_after(start, 90)
        assert renew(phone) == 400
        text = caplog.text + "".join(str(r.args) for r in caplog.records)
        for token in seen:
            assert token not in text
            assert token[4:] not in text
        for entry in AuditEvent.objects.all():
            assert phone.refresh not in str(entry.detail)


class TestVariable:
    def test_the_default(self) -> None:
        assert settings.HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS == 90

    @pytest.mark.parametrize(
        ("raw", "days"), [("30", "30"), ("", "90"), ("abc", "90"), ("0", "90"), ("366", "90")]
    )
    def test_read_from_the_environment(self, raw: str, days: str) -> None:
        code = "from housecairn import settings; print(settings.HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS)"
        result = _run_python(code, {"DEBUG": "true", "HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS": raw})
        assert result.returncode == 0, result.stderr
        assert result.stdout.split()[-1] == days
        if raw not in ("", "30"):
            assert "HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS is not valid" in result.stderr

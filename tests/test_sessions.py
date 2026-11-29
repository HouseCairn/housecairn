"""Sessions: idle and absolute limits, the list of sessions, ends on a security change
(docs/adr/0095)."""

import datetime
import re
import time
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal import auth as totp_auth
from allauth.usersessions.models import UserSession
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from housecairn.accounts import session_limits, sessions
from housecairn.accounts.models import User
from tests.conftest import PASSWORD
from tests.test_admin_login import current_code

pytestmark = pytest.mark.django_db

DAY = 24 * 3600
FIREFOX_ANDROID = "Mozilla/5.0 (Android 14; Mobile; rv:132.0) Gecko/132.0 Firefox/132.0"
SAFARI_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
)


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


def sign_in(user: User, *, remember: bool = False, user_agent: str = FIREFOX_ANDROID) -> Client:
    client = Client(HTTP_USER_AGENT=user_agent)
    data = {"login": user.email, "password": PASSWORD}
    if remember:
        data["remember"] = "on"
    response = client.post(reverse("account_login"), data)
    assert response.status_code == 302, response.content
    assert signed_in(client)
    return client


def signed_in(client: Client) -> bool:
    """Whether the next request of this client is signed in, as the server sees it."""
    response = client.get(reverse("more-security"))
    return response.status_code == 200


def session_key(client: Client) -> str:
    return client.cookies[settings.SESSION_COOKIE_NAME].value


def later(monkeypatch: pytest.MonkeyPatch, seconds: int) -> None:
    """Move the clock of the session limits forward."""
    import time

    real = time.time
    monkeypatch.setattr(sessions.time, "time", lambda: real() + seconds)


class TestVariables:
    @pytest.mark.parametrize("raw", ["", "  ", "abc", "0", "-3", "366", "7.5"])
    def test_an_empty_or_invalid_value_keeps_the_default(self, raw: str) -> None:
        assert session_limits.days_variable("X", 7, {"X": raw}) == 7

    def test_an_invalid_value_is_logged(self, caplog: pytest.LogCaptureFixture) -> None:
        session_limits.days_variable("X", 7, {"X": ""})
        assert not caplog.records
        session_limits.days_variable("X", 7, {"X": "never"})
        assert "X is not valid" in caplog.text

    @pytest.mark.parametrize(("raw", "days"), [("1", 1), (" 14 ", 14), ("365", 365)])
    def test_a_valid_value_is_read(self, raw: str, days: int) -> None:
        assert session_limits.days_variable("X", 7, {"X": raw}) == days

    def test_the_defaults(self) -> None:
        assert settings.HOUSECAIRN_SESSION_IDLE_DAYS == 7
        assert settings.HOUSECAIRN_SESSION_MAX_DAYS == 30
        assert settings.SESSION_COOKIE_AGE == 7 * DAY

    def test_the_idle_limit_is_never_above_the_absolute_one(self) -> None:
        assert session_limits.cookie_age(60, 30) == 30 * DAY
        assert session_limits.cookie_age(2, 30) == 2 * DAY


class TestIdleLimit:
    def test_the_stored_session_expires_after_the_idle_limit(self, alice: User) -> None:
        client = sign_in(alice)
        expires = Session.objects.get(session_key=session_key(client)).expire_date
        expected = timezone.now() + datetime.timedelta(days=7)
        assert abs((expires - expected).total_seconds()) < 60

    def test_a_session_unused_past_the_limit_is_signed_out(self, alice: User) -> None:
        client = sign_in(alice)
        Session.objects.filter(session_key=session_key(client)).update(
            expire_date=timezone.now() - datetime.timedelta(seconds=1)
        )
        assert not signed_in(client)

    def test_using_the_session_pushes_its_expiry_back(
        self, alice: User, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        client = sign_in(alice)
        key = session_key(client)
        soon = timezone.now() + datetime.timedelta(days=1)
        Session.objects.filter(session_key=key).update(expire_date=soon)
        # Within the hour: no write.
        assert signed_in(client)
        assert Session.objects.get(session_key=key).expire_date == soon
        later(monkeypatch, 2 * 3600)
        assert signed_in(client)
        assert Session.objects.get(session_key=key).expire_date > soon + datetime.timedelta(days=5)

    def test_remember_me_keeps_the_cookie_for_the_idle_limit(self, alice: User) -> None:
        client = sign_in(alice, remember=True)
        assert client.cookies[settings.SESSION_COOKIE_NAME]["max-age"] == 7 * DAY

    def test_without_remember_me_the_cookie_ends_with_the_browser(self, alice: User) -> None:
        client = sign_in(alice)
        assert client.cookies[settings.SESSION_COOKIE_NAME]["max-age"] == ""
        expires = Session.objects.get(session_key=session_key(client)).expire_date
        assert expires < timezone.now() + datetime.timedelta(days=7, minutes=1)

    @override_settings(HOUSECAIRN_SESSION_IDLE_DAYS=2, SESSION_COOKIE_AGE=2 * DAY)
    def test_the_variable_sets_the_limit(self, alice: User) -> None:
        client = sign_in(alice, remember=True)
        assert client.cookies[settings.SESSION_COOKIE_NAME]["max-age"] == 2 * DAY


class TestAbsoluteLimit:
    @pytest.mark.parametrize("remember", [False, True])
    def test_a_session_ends_after_the_limit_however_used(
        self, alice: User, monkeypatch: pytest.MonkeyPatch, remember: bool
    ) -> None:
        client = sign_in(alice, remember=remember)
        later(monkeypatch, 30 * DAY - 60)
        assert signed_in(client)
        later(monkeypatch, 30 * DAY)
        assert not signed_in(client)

    @override_settings(HOUSECAIRN_SESSION_MAX_DAYS=3)
    def test_the_variable_sets_the_limit(
        self, alice: User, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        client = sign_in(alice)
        later(monkeypatch, 3 * DAY)
        assert not signed_in(client)

    def test_a_session_of_before_the_update_is_signed_out_once(self, alice: User) -> None:
        client = sign_in(alice)
        session = client.session
        del session[sessions.SIGNED_IN_AT]
        session.save()
        assert not signed_in(client)
        # Signing in again opens a session that lasts.
        client.post(reverse("account_login"), {"login": alice.email, "password": PASSWORD})
        assert signed_in(client)
        assert signed_in(client)

    def test_force_login_counts_as_a_sign_in(self, client: Client, alice: User) -> None:
        client.force_login(alice)
        assert signed_in(client)
        assert UserSession.objects.filter(user=alice).count() == 1


class TestList:
    def test_the_list_shows_my_sessions_only(self, alice: User, bob: User) -> None:
        phone = sign_in(alice)
        sign_in(alice, user_agent=SAFARI_IPHONE)
        sign_in(bob, user_agent="Mozilla/5.0 (Windows NT 10.0) Edg/131.0 Chrome/131.0")
        response = phone.get(reverse("usersessions_list"))
        assert response.status_code == 200
        text = response.text
        assert "Firefox on Android" in text
        assert "Safari on iOS" in text
        assert "Edge" not in text
        assert text.count('name="session"') == 1
        assert "This device" in text

    def test_the_list_is_in_french(self, alice: User) -> None:
        client = sign_in(alice)
        response = client.get(reverse("usersessions_list"), HTTP_ACCEPT_LANGUAGE="fr")
        assert "Cet appareil" in response.text

    def test_no_client_address_is_kept(self, alice: User) -> None:
        sign_in(alice)
        sign_in(alice, user_agent=SAFARI_IPHONE)
        assert set(UserSession.objects.values_list("ip", flat=True)) == {sessions.NO_ADDRESS}

    def test_end_one_session(self, alice: User) -> None:
        phone = sign_in(alice)
        laptop = sign_in(alice, user_agent=SAFARI_IPHONE)
        tablet = sign_in(alice, user_agent=SAFARI_IPHONE)
        row = UserSession.objects.get(session_key=session_key(laptop))
        response = phone.post(reverse("usersessions_list"), {"session": row.pk})
        assert response.status_code == 302
        assert not signed_in(laptop)
        assert signed_in(phone)
        assert signed_in(tablet)

    def test_the_current_session_is_not_ended_from_its_row(self, alice: User) -> None:
        phone = sign_in(alice)
        row = UserSession.objects.get(session_key=session_key(phone))
        phone.post(reverse("usersessions_list"), {"session": row.pk})
        assert signed_in(phone)

    @pytest.mark.parametrize("value", ["", "abc", "999999"])
    def test_an_unknown_session_changes_nothing(self, alice: User, value: str) -> None:
        phone = sign_in(alice)
        other = sign_in(alice, user_agent=SAFARI_IPHONE)
        phone.post(reverse("usersessions_list"), {"session": value})
        assert signed_in(phone)
        assert signed_in(other)

    def test_another_persons_session_cannot_be_ended(self, alice: User, bob: User) -> None:
        phone = sign_in(alice)
        bobs = sign_in(bob)
        row = UserSession.objects.get(session_key=session_key(bobs))
        response = phone.post(reverse("usersessions_list"), {"session": row.pk}, follow=True)
        assert "already signed out" in response.text
        assert signed_in(bobs)
        # Nor all of them: "all the others" means the other sessions of the same person.
        phone.post(reverse("usersessions_list"))
        assert signed_in(bobs)

    def test_end_all_the_other_sessions(self, alice: User, bob: User) -> None:
        phone = sign_in(alice)
        others = [sign_in(alice, user_agent=SAFARI_IPHONE) for _ in range(2)]
        bobs = sign_in(bob)
        phone.post(reverse("usersessions_list"))
        assert signed_in(phone)
        assert not any(signed_in(c) for c in others)
        assert signed_in(bobs)
        assert UserSession.objects.filter(user=alice).count() == 1

    def test_signed_out_the_list_asks_to_sign_in(self, client: Client) -> None:
        response = client.get(reverse("usersessions_list"))
        assert response.status_code == 302
        assert reverse("account_login") in response["Location"]

    def test_security_and_sign_in_links_to_the_list(self, alice: User) -> None:
        client = sign_in(alice)
        assert reverse("usersessions_list") in client.get(reverse("more-security")).text


class TestSignIn:
    def test_signing_in_issues_a_new_session_key(self, alice: User) -> None:
        client = Client(HTTP_USER_AGENT=FIREFOX_ANDROID)
        anonymous = client.session
        anonymous["seen"] = True
        anonymous.save()
        before = session_key(client)
        response = client.post(
            reverse("account_login"), {"login": alice.email, "password": PASSWORD}
        )
        assert response.status_code == 302, response.content
        after = session_key(client)
        assert after != before
        assert not Session.objects.filter(session_key=before).exists()
        assert signed_in(client)


class TestSecurityChanges:
    def test_resetting_the_password_ends_the_other_sessions(self, alice: User) -> None:
        other = sign_in(alice)
        new = "another-long-passphrase-42"
        email = {
            "EMAIL_HOST": "smtp.example.com",
            "EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        }
        with override_settings(**email):
            client = Client(HTTP_USER_AGENT=SAFARI_IPHONE)
            client.post(reverse("account_reset_password"), {"email": alice.email})
            [message] = mail.outbox
            [url] = re.findall(r"https?://\S+/accounts/password/reset/key/\S+", str(message.body))
            response = client.get(url)
            assert response.status_code == 302, response.content
            response = client.post(response["Location"], {"password1": new, "password2": new})
            assert response.status_code == 302, response.content
        alice.refresh_from_db()
        assert alice.check_password(new)
        assert not signed_in(other)
        # The reset does not sign in, so a second factor would still be asked.
        assert not signed_in(client)
        assert not UserSession.objects.filter(user=alice).exists()

    def test_changing_the_password_ends_the_other_sessions(self, alice: User) -> None:
        phone = sign_in(alice)
        other = sign_in(alice, user_agent=SAFARI_IPHONE)
        new = "another-long-passphrase-42"
        response = phone.post(
            reverse("account_change_password"),
            {"oldpassword": PASSWORD, "password1": new, "password2": new},
        )
        assert response.status_code == 302
        assert signed_in(phone)
        assert not signed_in(other)
        assert UserSession.objects.filter(user=alice).count() == 1

    def test_adding_and_removing_an_authenticator_app_end_the_other_sessions(
        self,
        alice: User,
        django_capture_on_commit_callbacks: Callable[..., Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        phone = sign_in(alice)
        other = sign_in(alice, user_agent=SAFARI_IPHONE)
        # allauth asks for the password again before a second factor changes.
        phone.post(reverse("account_reauthenticate"), {"password": PASSWORD})
        response = phone.get(reverse("mfa_activate_totp"))
        assert response.status_code == 200, (response.status_code, response.get("Location"))
        secret = phone.session["mfa.totp.secret"]
        # allauth announces the new app once the transaction is committed.
        with django_capture_on_commit_callbacks(execute=True):
            response = phone.post(reverse("mfa_activate_totp"), {"code": current_code(secret)})
        assert response.status_code == 302, response.content
        assert Authenticator.objects.filter(user=alice, type=Authenticator.Type.TOTP).exists()
        assert signed_in(phone)
        assert not signed_in(other)

        # A sign-in from elsewhere, with the second factor, then the removal of the app. The
        # code that turned the app on is used up (docs/adr/0098): the next 30 seconds give one.
        later = time.time() + 30
        monkeypatch.setattr(totp_auth, "time", SimpleNamespace(time=lambda: later))
        laptop = Client(HTTP_USER_AGENT=SAFARI_IPHONE)
        laptop.post(reverse("account_login"), {"login": alice.email, "password": PASSWORD})
        laptop.post(reverse("mfa_authenticate"), {"code": current_code(secret)})
        assert signed_in(laptop)
        response = phone.post(reverse("mfa_deactivate_totp"))
        assert response.status_code == 302, response.content
        assert not Authenticator.objects.filter(user=alice, type=Authenticator.Type.TOTP).exists()
        assert signed_in(phone)
        assert not signed_in(laptop)


class TestDemonstration:
    @pytest.fixture
    def public(self, make_user: Callable[..., User]) -> User:
        return make_user("user@example.com")

    def test_a_public_account_sees_its_own_session_only(self, public: User) -> None:
        mine = sign_in(public)
        visitor = sign_in(public, user_agent=SAFARI_IPHONE)
        with override_settings(HOUSECAIRN_DEMO=True):
            response = mine.get(reverse("usersessions_list"))
            assert "Safari" not in response.text
            assert 'name="session"' not in response.text
            mine.post(reverse("usersessions_list"))
        assert signed_in(visitor)

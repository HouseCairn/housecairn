"""The `__Host-` prefix of the cookies (core/cookies.py, docs/adr/0099, ASVS 5.0 V3.3.3).

At the root over HTTPS, the session, CSRF, language, known device and messages cookies are
named `__Host-...`, which a browser keeps only when they are `Secure`, have `Path=/` and no
`Domain`. Under a prefix, or when they are not `Secure` (local HTTP), they keep their plain
name, which a browser keeps. The settings are those `settings.py` computes, read by running it
with the variables set, as in test_url_prefix.py.
"""

import os
import runpy
from collections.abc import Iterator
from http.cookies import Morsel
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from django.core import mail
from django.core.cache import cache
from django.http import HttpResponse
from django.test import Client, override_settings
from django.urls import reverse, set_script_prefix
from pytest_django.fixtures import Settings as SettingsWrapper

from housecairn.accounts import services
from housecairn.accounts.models import KnownDevice, User
from housecairn.core import cookies
from tests.conftest import PASSWORD

pytestmark = pytest.mark.django_db

SRC = Path(__file__).resolve().parents[1] / "src" / "housecairn"
PREFIX = "/housecairn"

# Every setting that names a cookie or decides its flags, as settings.py computes them.
COOKIE_SETTINGS = (
    "HOUSECAIRN_URL_PREFIX",
    "HOUSECAIRN_URL_PREFIX_HEADER",
    "FORCE_SCRIPT_NAME",
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
    "LANGUAGE_COOKIE_SECURE",
    "SESSION_COOKIE_PATH",
    "CSRF_COOKIE_PATH",
    "LANGUAGE_COOKIE_PATH",
    "SESSION_COOKIE_NAME",
    "CSRF_COOKIE_NAME",
    "LANGUAGE_COOKIE_NAME",
    "HOUSECAIRN_DEVICE_COOKIE_NAME",
    "HOUSECAIRN_MESSAGES_COOKIE_NAME",
)
NAMES = (
    "SESSION_COOKIE_NAME",
    "CSRF_COOKIE_NAME",
    "LANGUAGE_COOKIE_NAME",
    "HOUSECAIRN_DEVICE_COOKIE_NAME",
    "HOUSECAIRN_MESSAGES_COOKIE_NAME",
)

# The configurations a journey runs in: at the root over HTTPS, under a fixed prefix, and over
# plain HTTP as with DEBUG on (cookies without Secure).
CONFIGURATIONS: dict[str, dict[str, str]] = {
    "root": {},
    "prefix": {"HOUSECAIRN_URL_PREFIX": PREFIX},
    "http": {"SESSION_COOKIE_SECURE": "false", "CSRF_COOKIE_SECURE": "false"},
}


def computed(**variables: str) -> dict[str, Any]:
    """The cookie settings of settings.py, run with these environment variables."""
    with mock.patch.dict(os.environ, variables):
        found = runpy.run_path(str(SRC / "settings.py"))
    return {name: found[name] for name in COOKIE_SETTINGS}


@pytest.fixture(params=sorted(CONFIGURATIONS))
def configured(request: pytest.FixtureRequest, settings: SettingsWrapper) -> Iterator[str]:
    values = computed(**CONFIGURATIONS[request.param])
    for name, value in values.items():
        setattr(settings, name, value)
    # What django.setup() does in the web process.
    set_script_prefix((settings.FORCE_SCRIPT_NAME or "") + "/")
    yield request.param
    set_script_prefix("/")


def attributes(morsel: Morsel[str]) -> dict[str, str]:
    """The attributes of a Set-Cookie header, as the browser reads them (lowercase names)."""
    header = morsel.OutputString()
    parts = [part.strip() for part in header.split(";")[1:]]
    found: dict[str, str] = {}
    for part in parts:
        key, _sep, value = part.partition("=")
        found[key.lower()] = value
    return found


def assert_kept_by_a_browser(response: HttpResponse, name: str, *, path: str) -> None:
    """The cookie `name` of `response` is one a browser keeps, with the expected path."""
    assert name in response.cookies, sorted(response.cookies)
    found = attributes(response.cookies[name])
    assert "domain" not in found
    assert found["path"] == path
    if name.startswith(cookies.HOST_PREFIX):
        # RFC 6265bis, 4.1.3.2: Secure, Path=/ and no Domain, or the browser drops it.
        assert "secure" in found
        assert path == "/"


# ---------- the rule ----------


class TestRule:
    @pytest.mark.parametrize(
        ("secure", "url_prefix", "header", "expected"),
        [
            (True, "", "", "__Host-sessionid"),
            (False, "", "", "sessionid"),
            (True, "/housecairn", "", "sessionid"),
            (True, "", "X-Ingress-Path", "sessionid"),
            (False, "/housecairn", "X-Ingress-Path", "sessionid"),
        ],
    )
    def test_the_prefix_needs_secure_and_the_root(
        self, secure: bool, url_prefix: str, header: str, expected: str
    ) -> None:
        found = cookies.name(
            cookies.SESSION, secure=secure, url_prefix=url_prefix, prefix_header=header
        )
        assert found == expected

    def test_at_the_root_over_https_every_cookie_takes_it(self) -> None:
        found = computed()
        assert found["SESSION_COOKIE_SECURE"]
        assert found["CSRF_COOKIE_SECURE"]
        assert found["LANGUAGE_COOKIE_SECURE"]
        assert [found[name] for name in NAMES] == [
            "__Host-sessionid",
            "__Host-csrftoken",
            "__Host-django_language",
            "__Host-housecairn_device",
            "__Host-messages",
        ]
        assert found["SESSION_COOKIE_PATH"] == found["CSRF_COOKIE_PATH"] == "/"

    @pytest.mark.parametrize(
        "variables",
        [
            {"HOUSECAIRN_URL_PREFIX": PREFIX},
            {"HOUSECAIRN_URL_PREFIX_HEADER": "X-Ingress-Path"},
            {"DEBUG": "true"},
        ],
        ids=["prefix", "prefix-header", "debug"],
    )
    def test_under_a_prefix_or_without_secure_the_names_stay(
        self, variables: dict[str, str]
    ) -> None:
        found = computed(**variables)
        assert [found[name] for name in NAMES] == [
            "sessionid",
            "csrftoken",
            "django_language",
            "housecairn_device",
            "messages",
        ]

    def test_each_cookie_follows_its_own_secure_flag(self) -> None:
        found = computed(SESSION_COOKIE_SECURE="false")
        # The session cookie is not Secure: it keeps its name, and so do those that follow it.
        assert found["SESSION_COOKIE_NAME"] == "sessionid"
        assert found["LANGUAGE_COOKIE_SECURE"] is False
        assert found["LANGUAGE_COOKIE_NAME"] == "django_language"
        assert found["HOUSECAIRN_DEVICE_COOKIE_NAME"] == "housecairn_device"
        assert found["HOUSECAIRN_MESSAGES_COOKIE_NAME"] == "messages"
        # The CSRF cookie still is.
        assert found["CSRF_COOKIE_NAME"] == "__Host-csrftoken"


# ---------- the journeys ----------


class TestJourney:
    def test_sign_in_then_a_post_with_its_csrf_token(
        self, configured: str, settings: SettingsWrapper, alice: User
    ) -> None:
        path = PREFIX if configured == "prefix" else "/"
        client = Client(enforce_csrf_checks=True)
        login = reverse("account_login")
        page = client.get(login)
        assert page.status_code == 200
        csrf = settings.CSRF_COOKIE_NAME
        assert csrf.startswith(cookies.HOST_PREFIX) is (configured == "root")
        assert_kept_by_a_browser(page, csrf, path=path)
        response = client.post(
            login,
            {
                "login": alice.email,
                "password": PASSWORD,
                "csrfmiddlewaretoken": client.cookies[csrf].value,
            },
        )
        assert response.status_code == 302
        session = settings.SESSION_COOKIE_NAME
        assert session.startswith(cookies.HOST_PREFIX) is (configured == "root")
        assert_kept_by_a_browser(response, session, path=path)
        assert "httponly" in attributes(response.cookies[session])
        # Over plain HTTP the cookies are not Secure, so a browser keeps them there.
        assert ("secure" in attributes(response.cookies[session])) is (configured != "http")
        # Signed in: the next page knows the person.
        assert client.get(reverse("index")).status_code == 200
        # A POST without the token is refused; with it, it passes.
        language = reverse("set_language")
        assert client.post(language, {"language": "fr"}).status_code == 403
        token = client.cookies[csrf].value
        answer = client.post(language, {"language": "fr", "csrfmiddlewaretoken": token})
        assert answer.status_code == 302
        assert_kept_by_a_browser(answer, settings.LANGUAGE_COOKIE_NAME, path=path)
        # HTMX sends the token in a header, read from the page, never from the cookie.
        headers = {"X-CSRFToken": token}
        assert client.post(language, {"language": "en"}, headers=headers).status_code == 302

    def test_the_messages_cookie_is_named_alike(
        self, configured: str, settings: SettingsWrapper, alice: User
    ) -> None:
        path = PREFIX if configured == "prefix" else "/"
        client = Client()
        client.force_login(alice)
        response = client.post(reverse("account_logout"))
        assert response.status_code == 302
        name = settings.HOUSECAIRN_MESSAGES_COOKIE_NAME
        assert_kept_by_a_browser(response, name, path=path)
        # The next page reads it, under that name.
        page = client.get(reverse("account_login"))
        assert "You have signed out." in page.content.decode()


# ---------- the cookie of a known device ----------


@pytest.fixture
def _email() -> Iterator[None]:
    cache.clear()
    with override_settings(
        EMAIL_HOST="smtp.example.com",
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        ACCOUNT_EMAIL_NOTIFICATIONS=True,
    ):
        yield
    cache.clear()


def sign_in(client: Client, user: User) -> HttpResponse:
    response = client.post(reverse("account_login"), {"login": user.email, "password": PASSWORD})
    assert response.status_code == 302
    return response


@pytest.mark.usefixtures("_email")
class TestKnownDevice:
    def test_the_cookie_is_a_host_cookie(self, client: Client, alice: User) -> None:
        response = sign_in(client, alice)
        name = services.device_cookie_name()
        assert name == "__Host-housecairn_device"
        assert_kept_by_a_browser(response, name, path="/")
        assert "httponly" in attributes(response.cookies[name])

    def test_a_device_known_under_the_name_of_before_sends_no_alert(
        self, client: Client, alice: User
    ) -> None:
        sign_in(client, alice)
        secret = client.cookies[services.device_cookie_name()].value
        assert KnownDevice.objects.filter(user=alice).count() == 1
        sign_in(Client(), alice)  # a second device: the account now has others
        mail.outbox.clear()
        # The browser of before the update: only the old name, and no session.
        before = Client()
        before.cookies[services.LEGACY_DEVICE_COOKIE] = secret
        response = sign_in(before, alice)
        assert mail.outbox == []
        assert KnownDevice.objects.filter(user=alice).count() == 2
        # Its cookie moves to the new name, with the same secret; the old one is removed.
        assert response.cookies[services.device_cookie_name()].value == secret
        removed = attributes(response.cookies[services.LEGACY_DEVICE_COOKIE])
        assert removed["max-age"] == "0"
        assert removed["path"] == "/"

    def test_an_unknown_cookie_under_the_name_of_before_is_a_new_device(
        self, client: Client, alice: User
    ) -> None:
        sign_in(client, alice)
        mail.outbox.clear()
        thief = Client()
        thief.cookies[services.LEGACY_DEVICE_COOKIE] = "guessed-secret"
        response = sign_in(thief, alice)
        assert len(mail.outbox) == 1
        assert response.cookies[services.device_cookie_name()].value != "guessed-secret"

    def test_under_a_prefix_there_is_one_name(
        self, settings: SettingsWrapper, client: Client, alice: User
    ) -> None:
        settings.HOUSECAIRN_DEVICE_COOKIE_NAME = cookies.DEVICE
        response = sign_in(client, alice)
        secret = response.cookies[cookies.DEVICE].value
        client.logout()
        client.cookies[cookies.DEVICE] = secret
        mail.outbox.clear()
        again = sign_in(client, alice)
        assert mail.outbox == []
        assert cookies.DEVICE not in again.cookies

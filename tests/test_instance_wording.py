"""The words of the administration of the instance and of the guide (design/patterns.md, Words;
lot T6).

A page of the administration opens on one short line. A setting keeps a short help, its range,
its default and what it means for security; what the help leaves out is folded under
**Details**. The guide opens on one line, and the banner of the example home says only that its
data is fictional.
"""

import json
import re
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from allauth.account.internal.userkit import user_id_to_str
from django.conf import settings
from django.test import Client
from django.urls import reverse
from django.utils import translation

from housecairn.accounts.models import User
from housecairn.guide.services import create_example_home
from housecairn.homes.models import Home
from housecairn.instance import registry
from tests.test_design_length import words

pytestmark = pytest.mark.django_db

DESIGN = Path(settings.BASE_DIR).parents[1] / "design"


@pytest.fixture
def admin_client(client: Client, make_user: Callable[..., User]) -> Client:
    admin = make_user("admin@example.com", is_staff=True, is_superuser=True)
    client.force_login(admin)
    session = client.session
    session["account_authentication_methods"] = [{"method": "password", "at": time.time()}]
    session["account_authentication_methods_user"] = user_id_to_str(admin)
    session.save()
    return client


def get(client: Client, url: str, language: str = "en") -> str:
    response = client.get(url, HTTP_ACCEPT_LANGUAGE=language)
    assert response.status_code == 200
    return response.content.decode()


def folded(html: str, text: str) -> bool:
    """Whether `text` is inside a `details` block of the page."""
    at = html.index(text)
    return html.rfind("<details", 0, at) > html.rfind("</details>", 0, at)


def section(name: str) -> str:
    return reverse("instance:settings", kwargs={"section": name})


class TestPagesOpenOnOneLine:
    def test_the_overview(self, admin_client: Client) -> None:
        html = get(admin_client, reverse("instance:overview"))
        assert "You can't see the content of homes you don't belong to." in html
        assert "You run this instance" not in html
        assert "Outgoing email is not set up. Set it up to invite people." in html

    def test_the_index_of_the_settings(self, admin_client: Client) -> None:
        html = get(admin_client, reverse("instance:settings"))
        assert "An environment variable overrides and locks a field." in html
        assert "Without a variable, the value you choose is stored" not in html

    def test_the_server_folds_why_it_is_read_only(self, admin_client: Client) -> None:
        html = get(admin_client, section("server"))
        assert "Set by environment variables only. No secret is shown." in html
        assert folded(html, "before it has a database")

    def test_the_files_of_the_homes(self, admin_client: Client) -> None:
        html = get(admin_client, reverse("instance:usage"))
        assert "per home, deleted files included until purged." in html
        assert "you see no name, no member and no file" not in html

    def test_the_providers_fold_the_rule_of_linking(self, admin_client: Client) -> None:
        html = get(admin_client, reverse("instance:providers"))
        assert "Sign-in with an OpenID Connect provider." in html
        assert folded(html, "An identity never joins an existing account by its address")
        assert "No provider yet.</p>" in html
        assert "Checks the issuer's OpenID configuration; nothing is saved." in html

    def test_the_mail_test_says_nothing_is_sent(self, admin_client: Client) -> None:
        html = get(admin_client, section("email"))
        assert "Connects with the settings in force; nothing is sent." in html
        assert "You can save without testing." not in html


class TestSettings:
    def test_every_help_holds_12_words_at_most(self) -> None:
        for language in ("en", "fr"):
            with translation.override(language):
                long = {s.key: str(s.help) for s in registry.SETTINGS.values()}
                long = {
                    k: v for k, v in long.items() if words(v) > (12 if language == "en" else 14)
                }
            assert not long, (language, long)

    def test_the_security_consequence_stays_in_sight(self, admin_client: Client) -> None:
        html = get(admin_client, section("notifications"))
        for shown in (
            "Any account can then make the server call your local network.",
            "The browser&#x27;s push service sees when one is sent, not its content.",
        ):
            assert shown in html
            assert not folded(html, shown)
        assert folded(html, "Loopback and cloud metadata addresses stay refused.")
        assert folded(html, "Google, Mozilla or Apple")
        projects = get(admin_client, section("projects"))
        assert "The server then reads each linked page. Public addresses only." in projects
        assert folded(projects, "Private networks and cloud metadata stay refused.")

    def test_the_detail_is_folded_under_details(self, admin_client: Client) -> None:
        html = get(admin_client, section("signup"))
        assert "From 8 to 24; 16 takes the browser about a second." in html
        assert folded(html, "Zero bits the browser must find before signing up")
        summary = re.search(r"<summary>([^<]*)</summary>", html)
        assert summary is not None
        assert summary.group(1) == "Details"
        french = get(admin_client, section("signup"), "fr")
        assert "<summary>Détails</summary>" in french

    def test_a_setting_without_detail_has_no_fold(self, admin_client: Client) -> None:
        assert "<details" not in get(admin_client, section("email"))


class TestGuide:
    def test_the_guide_opens_on_one_line(self, client: Client, alice: User) -> None:
        client.force_login(alice)
        html = get(client, reverse("guide:index"))
        assert "Five short scenarios on an example home." in html
        assert "in one press when you are done" not in html

    def test_the_banner_says_only_that_the_data_is_fictional(
        self, client: Client, alice: User
    ) -> None:
        home: Home = create_example_home(alice, language="en")
        client.force_login(alice)
        html = get(client, reverse("tasks:today", kwargs={"home_id": home.id}))
        assert "Fictional data to try HouseCairn." in html
        assert "It stays on this instance." not in html

    def test_a_scenario_ahead_says_what_is_missing_in_one_line(
        self, client: Client, alice: User
    ) -> None:
        create_example_home(alice, language="en")
        client.force_login(alice)
        html = get(client, reverse("guide:scenario", kwargs={"scenario": "recurring-task"}))
        assert "The earlier scenarios are not all done." in html
        assert "so that you can start here" not in html

    def test_the_hook_of_the_recurring_task(self) -> None:
        for path in (DESIGN / "guide.json", Path(settings.BASE_DIR) / "guide" / "guide.json"):
            document = json.loads(path.read_text(encoding="utf-8"))
            scenario = next(s for s in document["scenarios"] if s["id"] == "recurring-task")
            assert scenario["summary"] == {
                "en": "Never forget a recurring task.",
                "fr": "N'oubliez plus une tâche récurrente.",
            }

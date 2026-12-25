"""A request in place that fails says so (design guide, "Actions in place").

HTMX swaps nothing when the network is down, when the server answers 4xx or 5xx or when the
session ended, so "Done" used to look like it did nothing. `static/js/request-errors.js` puts a
message in the live region of the undo banner. The behaviour of the script is checked in a
browser (`tests/e2e/request_failure_checks.py`, run by the UI workflow); the tests here check the
page that carries the script and its texts, and read its source for the events it must handle, so
that removing one fails the ordinary suite too.
"""

import re
from pathlib import Path

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from tests.conftest import PASSWORD
from tests.htmlscan import inline_code_problems, script_tags

pytestmark = pytest.mark.django_db

STATIC = Path(__file__).resolve().parents[1] / "src" / "housecairn" / "static"
SCRIPT = (STATIC / "js" / "request-errors.js").read_text()
STYLE = (STATIC / "css" / "tasks.css").read_text()

TEXTS = (
    "server-error",
    "unreachable",
    "refused",
    "timeout",
    "session",
    "session-read",
    "failed-read",
)


def _signed_in(alice: User) -> Client:
    client = Client()
    assert client.login(username=alice.email, password=PASSWORD)
    return client


def _tag(html: str) -> dict[str, str | None]:
    tags = [t for t in script_tags(html) if (t.get("src") or "").endswith("js/request-errors.js")]
    assert len(tags) == 1, "the page loads static/js/request-errors.js once"
    return tags[0]


class TestThePage:
    def test_a_signed_in_page_loads_the_script_with_its_texts(
        self, alice: User, alice_home: Home
    ) -> None:
        html = _signed_in(alice).get(reverse("tasks:today", args=[alice_home.id])).text
        tag = _tag(html)
        assert tag.get("data-login-path") == reverse("account_login")
        for name in TEXTS:
            assert tag.get(f"data-{name}"), f"data-{name} is empty"
        assert inline_code_problems(html) == []

    def test_the_region_that_receives_the_message_is_live(
        self, alice: User, alice_home: Home
    ) -> None:
        html = _signed_in(alice).get(reverse("tasks:today", args=[alice_home.id])).text
        assert re.search(r'<div id="undo-region"[^>]*aria-live="polite"', html)

    def test_a_signed_out_page_has_neither_region_nor_script(self, client: Client) -> None:
        html = client.get(reverse("account_login")).text
        assert "request-errors.js" not in html

    def test_a_request_that_never_answers_ends(self, alice: User, alice_home: Home) -> None:
        """HTMX has no timeout by default: a request that hangs would keep the button off."""
        html = _signed_in(alice).get(reverse("tasks:today", args=[alice_home.id])).text
        config = re.search(r"<meta name=.htmx-config. content='([^']+)'", html)
        assert config is not None
        assert '"timeout": 30000' in config.group(1)

    def test_the_texts_are_in_french_too(self, alice: User, alice_home: Home) -> None:
        html = (
            _signed_in(alice)
            .get(reverse("tasks:today", args=[alice_home.id]), headers={"Accept-Language": "fr"})
            .text
        )
        tag = _tag(html)
        assert tag["data-server-error"] == (
            "Erreur du serveur. Rechargez la page pour voir si c'est enregistré."
        )
        assert tag["data-unreachable"] == (
            "Serveur injoignable. Rechargez la page pour voir si c'est enregistré."
        )
        assert tag["data-failed-read"] == "Mise à jour impossible. Réessayez."

    @pytest.mark.parametrize("language", ["en", "fr"])
    @pytest.mark.parametrize("name", ["timeout", "server-error", "unreachable"])
    def test_a_failure_after_which_the_server_may_have_acted_never_says_not_saved(
        self, alice: User, alice_home: Home, language: str, name: str
    ) -> None:
        """A timeout, a 5xx (a 502 or 504 can follow a write) or a lost connection: the server
        may have done the work before the answer was lost."""
        html = (
            _signed_in(alice)
            .get(
                reverse("tasks:today", args=[alice_home.id]), headers={"Accept-Language": language}
            )
            .text
        )
        said = (_tag(html).get(f"data-{name}") or "").lower()
        assert said
        assert "not saved" not in said
        assert "pas enregistré" not in said
        assert "reload" in said or "rechargez" in said

    @pytest.mark.parametrize("language", ["en", "fr"])
    def test_a_refusal_before_any_action_says_that_nothing_was_saved(
        self, alice: User, alice_home: Home, language: str
    ) -> None:
        html = (
            _signed_in(alice)
            .get(
                reverse("tasks:today", args=[alice_home.id]), headers={"Accept-Language": language}
            )
            .text
        )
        tag = _tag(html)
        for name in ("refused", "session"):
            said = (tag.get(f"data-{name}") or "").lower()
            assert "not saved" in said or "pas enregistré" in said, name


class TestTheScript:
    @pytest.mark.parametrize(
        "event",
        [
            "htmx:sendError",
            "htmx:responseError",
            "htmx:timeout",
            "htmx:beforeSwap",
            "htmx:beforeRequest",
        ],
    )
    def test_it_listens_to_the_event(self, event: str) -> None:
        assert f'"{event}"' in SCRIPT

    def test_a_server_error_and_a_lost_connection_never_say_not_saved(self) -> None:
        """The 5xx branch of `htmx:responseError` and `htmx:sendError` must not use the text of
        a refusal or of an ended session: the server may have written before the answer was lost."""
        assert "text.serverError" in SCRIPT
        assert "text.unreachable" in SCRIPT
        assert not re.search(r"text\.failed(?!Read)\b", SCRIPT)
        # Only a 4xx says "Not saved" among the responses, and only once.
        assert len(re.findall(r"text\.refused\b", SCRIPT)) == 1
        refused_branch = re.search(
            r"status >= 400 && status < 500\) \{\s*failed\(event, text\.refused\);", SCRIPT
        )
        assert refused_branch is not None

    def test_it_announces_the_message(self) -> None:
        assert 'setAttribute("role", "alert")' in SCRIPT

    def test_it_keeps_the_banner_of_the_previous_action(self) -> None:
        """The message is added beside the banner, whose Undo stays; it never replaces it."""
        assert "appendChild" in SCRIPT
        assert "innerHTML" not in SCRIPT

    def test_it_does_not_swap_the_sign_in_page_into_a_row(self) -> None:
        assert "shouldSwap = false" in SCRIPT

    def test_it_writes_no_html_from_data(self) -> None:
        assert "innerHTML" not in SCRIPT
        assert "insertAdjacentHTML" not in SCRIPT

    def test_it_queues_nothing(self) -> None:
        assert "localStorage" not in SCRIPT
        assert "indexedDB" not in SCRIPT

    def test_the_message_has_its_style(self) -> None:
        assert ".undo-banner-error" in STYLE

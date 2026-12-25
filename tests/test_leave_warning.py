"""A form filled in and not sent asks before it is left (design guide, "Forms").

`static/js/leave-warning.js` asks through `beforeunload` and through a click on a link (Safari on
iOS does not honour `beforeunload` reliably). Its behaviour is checked in a browser
(`tests/e2e/request_failure_checks.py`, run by the UI workflow); the tests here check the page
that carries the script, the forms it watches and the ones it leaves alone, and read its source
for what it must do, so that removing one fails the ordinary suite too.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.rooms import services as room_services
from tests.conftest import PASSWORD
from tests.htmlscan import inline_code_problems, script_tags

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parents[1] / "src" / "housecairn"
SCRIPT = (ROOT / "static" / "js" / "leave-warning.js").read_text()
CANCEL = re.compile(r"<a\b[^>]*>\s*\{%\s*translate\s+\"Cancel\"\s*%\}\s*</a>")


def _signed_in(alice: User) -> Client:
    client = Client()
    assert client.login(username=alice.email, password=PASSWORD)
    return client


class _Forms(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "form":
            self.forms.append(dict(attrs))


def _forms(html: str) -> list[dict[str, str | None]]:
    parser = _Forms()
    parser.feed(html)
    return parser.forms


def _tag(html: str) -> dict[str, str | None]:
    tags = [t for t in script_tags(html) if (t.get("src") or "").endswith("js/leave-warning.js")]
    assert len(tags) == 1, "the page loads static/js/leave-warning.js once"
    return tags[0]


class TestThePage:
    def test_a_signed_in_page_loads_the_script_with_its_question(
        self, alice: User, alice_home: Home
    ) -> None:
        html = _signed_in(alice).get(reverse("tasks:create", args=[alice_home.id])).text
        assert _tag(html)["data-message"] == (
            "You have unsaved changes. Leave this page and lose them?"
        )
        assert inline_code_problems(html) == []

    def test_the_question_is_in_french_too(self, alice: User, alice_home: Home) -> None:
        html = (
            _signed_in(alice)
            .get(reverse("tasks:create", args=[alice_home.id]), headers={"Accept-Language": "fr"})
            .text
        )
        assert _tag(html)["data-message"] == (
            "Vous avez des modifications non enregistrées. Quitter cette page et les perdre ?"
        )

    def test_a_signed_out_page_does_not_load_it(self, client: Client) -> None:
        assert "leave-warning.js" not in client.get(reverse("account_login")).text


class TestTheFormsItWatches:
    """It watches a form that posts and neither saves itself nor works through HTMX."""

    def test_the_creation_form_of_a_task_is_watched(self, alice: User, alice_home: Home) -> None:
        html = _signed_in(alice).get(reverse("tasks:create", args=[alice_home.id])).text
        form = next(f for f in _forms(html) if "data-task-form" in f)
        assert (form.get("method") or "").lower() == "post"
        assert "data-autosave" not in form
        assert not [name for name in form if name.startswith("hx-")]

    def test_the_creation_form_of_a_room_is_watched(self, alice: User, alice_home: Home) -> None:
        html = _signed_in(alice).get(reverse("rooms:create", args=[alice_home.id])).text
        form = next(
            f for f in _forms(html) if (f.get("method") or "").lower() == "post" and "class" in f
        )
        assert "data-autosave" not in form
        assert not [name for name in form if name.startswith("hx-")]

    def test_the_sheet_that_saves_itself_is_left_alone(self, alice: User, alice_home: Home) -> None:
        room = room_services.create_room(alice, alice_home, name="Kitchen")
        html = _signed_in(alice).get(reverse("rooms:edit", args=[alice_home.id, room.id])).text
        assert [f for f in _forms(html) if "data-autosave" in f], "its fields are saved one by one"


class TestAnExplicitCancel:
    def test_every_cancel_link_leaves_without_asking(self) -> None:
        """A person who presses Cancel chose to drop what was typed."""
        found = 0
        for path in sorted((ROOT / "templates").rglob("*.html")):
            for match in CANCEL.finditer(path.read_text()):
                found += 1
                assert "data-discard" in match.group(0), (
                    f"{path.relative_to(ROOT)}: {match.group(0)}"
                )
        assert found >= 10


class TestTheScript:
    @pytest.mark.parametrize("marker", ['"beforeunload"', '"click"', "window.confirm", '"submit"'])
    def test_it_asks_through_each_door(self, marker: str) -> None:
        assert marker in SCRIPT

    def test_a_click_is_seen_before_the_page_handles_it(self) -> None:
        """The listener is on the capture phase, so that a refusal stops the navigation."""
        assert re.search(r'addEventListener\(\s*"click",[\s\S]*?\btrue\s*\)', SCRIPT)
        assert "stopImmediatePropagation" in SCRIPT

    @pytest.mark.parametrize("marker", ["data-autosave", "data-discard", '"hx-"', "method"])
    def test_it_leaves_alone_what_is_not_a_form_to_fill(self, marker: str) -> None:
        assert marker in SCRIPT

    def test_a_form_that_came_back_with_errors_counts_as_changed(self) -> None:
        assert "[data-form-errors]" in SCRIPT

    def test_it_keeps_no_draft(self) -> None:
        for storage in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
            assert storage not in SCRIPT

    def test_it_writes_no_html_from_data(self) -> None:
        assert "innerHTML" not in SCRIPT

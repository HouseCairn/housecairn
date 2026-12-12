"""The words of the budget and of projects (design/patterns.md, Words; lot T3 of the audit).

- The Upkeep tab shows no Committed and no Used: a task has no quote, so its committed amount is
  always zero and what it used is what it paid. The projects and the rooms keep both.
- How a tab counts is folded in `components/how_counted.html`, never written above the table.
- An empty tab says what to do in one sentence, with the button that does it.
"""

import datetime
from decimal import Decimal
from html.parser import HTMLParser

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.projects.models import BudgetLine, Project
from housecairn.rooms.models import Room
from housecairn.tasks import services as task_services

pytest_plugins = ("tests.rooms_fixtures", "tests.projects_fixtures")
pytestmark = pytest.mark.django_db


class _Page(HTMLParser):
    """The column heads, the labels of the cells, the links and the folded help of a page."""

    def __init__(self) -> None:
        super().__init__()
        self.heads: list[str] = []
        self.cell_labels: list[str] = []
        self.links: list[str] = []
        self.help: list[tuple[bool, str]] = []  # (open, text) of each help-details block
        self._head = False
        self._help_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "th" and attributes.get("scope") == "col":
            self._head = True
            self.heads.append("")
        if tag == "td" and attributes.get("data-label"):
            self.cell_labels.append(attributes["data-label"] or "")
        if tag == "a":
            self.links.append(attributes.get("href") or "")
        if tag == "details" and "help-details" in (attributes.get("class") or ""):
            self.help.append(("open" in attributes, ""))
            self._help_depth = 1
        elif tag == "details" and self._help_depth:
            self._help_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "th":
            self._head = False
        if tag == "details" and self._help_depth:
            self._help_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._head:
            self.heads[-1] += data.strip()
        if self._help_depth:
            is_open, text = self.help[-1]
            self.help[-1] = (is_open, f"{text} {data.strip()}".strip())


def page(client: Client, name: str, home: Home, query: str = "") -> tuple[str, _Page]:
    response = client.get(
        reverse(f"budget:{name}", kwargs={"home_id": home.id}) + query,
        HTTP_ACCEPT_LANGUAGE="en",
    )
    assert response.status_code == 200
    parsed = _Page()
    parsed.feed(response.content.decode())
    return response.content.decode(), parsed


def this_year() -> str:
    return f"?year={task_services.today().year}"


@pytest.fixture
def upkeep_task(alice: User, alice_home: Home) -> None:
    task_services.create_task(
        alice,
        alice_home,
        title="Clean the gutters",
        due_on=task_services.today() + datetime.timedelta(days=1),
        labour_budget=Decimal("50"),
    )


class TestThreeAmounts:
    def test_the_upkeep_shows_no_committed_and_no_used(
        self, signed_in: Client, alice_home: Home, upkeep_task: None
    ) -> None:
        html, parsed = page(signed_in, "tasks", alice_home, this_year())
        assert parsed.heads == [
            "Task",
            "Estimate each time",
            "Cost a year",
            "Planned",
            "Paid",
            "Where it stands",
            "Paid in all",
        ]
        assert "Committed" not in parsed.cell_labels
        assert "Used" not in parsed.cell_labels
        assert {"Planned", "Paid", "Where it stands"} <= set(parsed.cell_labels)
        assert "<progress" in html  # the gauge stays, next to Paid

    def test_the_gauge_of_the_upkeep_says_paid(
        self, signed_in: Client, alice_home: Home, living_room_project: Project, upkeep_task: None
    ) -> None:
        # Used is not shown in Upkeep, so its gauge, next to Paid, says paid; same figure.
        html, parsed = page(signed_in, "tasks", alice_home, this_year())
        assert "0 % paid" in html
        assert "% used" not in html
        assert 'aria-label="Paid against planned"' in html
        assert "what it used is what it paid" not in html
        assert "The gauge is the share of the planned amount paid." in parsed.help[0][1]
        # The projects keep Used, and their gauge says used.
        projects, _parsed = page(signed_in, "projects", alice_home, this_year())
        assert "0 % used" in projects
        assert "% paid" not in projects

    @pytest.mark.parametrize("name", ["projects", "rooms"])
    def test_the_projects_and_the_rooms_keep_the_three_amounts(
        self,
        signed_in: Client,
        alice_home: Home,
        living_room_project: Project,
        upkeep_task: None,
        name: str,
    ) -> None:
        _html, parsed = page(signed_in, name, alice_home, this_year())
        for label in ("Planned", "Committed", "Paid", "Used", "Where it stands"):
            assert label in parsed.heads, label
            assert label in parsed.cell_labels, label


class TestHowItIsCounted:
    @pytest.mark.parametrize(
        ("name", "rule", "gone"),
        [
            (
                "overview",
                "Spent is the more of committed and paid, line by line.",
                "The stock a done task used is counted under Materials.",
            ),
            (
                "tasks",
                "A task of a project counts in its project.",
                "The tasks that are in no project",
            ),
            (
                "projects",
                "Each project counts in one year, the year it starts.",
                "Each project is counted in one year",
            ),
            ("rooms", "shared evenly between their rooms", None),
        ],
    )
    def test_each_tab_folds_its_rules(
        self,
        signed_in: Client,
        alice_home: Home,
        living_room_project: Project,
        upkeep_task: None,
        name: str,
        rule: str,
        gone: str | None,
    ) -> None:
        html, parsed = page(signed_in, name, alice_home, this_year())
        assert len(parsed.help) == 1
        is_open, text = parsed.help[0]
        assert not is_open
        assert text.startswith("How it is counted")
        assert rule in text
        if gone:
            assert gone not in html
        assert "Budget in Sure" not in html

    def test_the_upkeep_says_what_it_lists_in_one_line(
        self, signed_in: Client, alice_home: Home, upkeep_task: None
    ) -> None:
        year = task_services.today().year
        html, _parsed = page(signed_in, "tasks", alice_home, this_year())
        assert f"Tasks outside projects, for {year}." in html


class TestEmptyTabs:
    @pytest.mark.parametrize(
        ("name", "sentence", "button", "target"),
        [
            ("tasks", "No task has an estimate or a cost yet.", "Add a task", "tasks:create"),
            ("projects", "No project yet.", "Add a project", "projects:create"),
            ("rooms", "No budget for this year.", "Add a project", "projects:create"),
        ],
    )
    def test_one_sentence_and_the_button_that_does_it(
        self,
        signed_in: Client,
        client: Client,
        reader: User,
        alice_home: Home,
        name: str,
        sentence: str,
        button: str,
        target: str,
    ) -> None:
        html, parsed = page(signed_in, name, alice_home, this_year())
        assert f'<p class="empty">{sentence}</p>' in html
        create = reverse(target, kwargs={"home_id": alice_home.id})
        assert any(link.startswith(create) for link in parsed.links)
        assert f">{button}</a>" in html
        # A read-only member cannot add anything: no button.
        client.force_login(reader)
        html, parsed = page(client, name, alice_home, this_year())
        assert f'<p class="empty">{sentence}</p>' in html
        assert not any(link.startswith(create) for link in parsed.links)

    def test_an_empty_room_offers_a_project_of_that_room(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        room_id = owner_room.id
        response = signed_in.get(
            reverse("budget:room", kwargs={"home_id": alice_home.id, "room_id": room_id}),
            HTTP_ACCEPT_LANGUAGE="en",
        )
        html = response.content.decode()
        assert '<p class="empty">No budget for this room this year.</p>' in html
        create = reverse("projects:create", kwargs={"home_id": alice_home.id})
        assert f"{create}?rooms={room_id}" in html


class TestNothingAnnouncedThatDoesNotExist:
    def test_the_quote_form_does_not_promise_a_connection(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        response = signed_in.get(
            reverse("projects:quote-create", args=[alice_home.id, living_room_project.id]),
            HTTP_ACCEPT_LANGUAGE="en",
        )
        html = response.content.decode()
        assert "Document in Paperless-ngx" in html  # the fields stay: they hold a link
        assert "later connection" not in html
        assert "nothing reads" not in html

    def test_the_paid_of_a_budget_line_does_not_promise_sure(self) -> None:
        # The help of the model field is the description of the API (rule 9).
        help_text = str(BudgetLine._meta.get_field("paid").help_text)
        assert help_text == "What has been paid so far."
        assert "Sure" not in help_text

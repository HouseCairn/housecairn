"""Costs: one page, one meaning of Left, nothing empty on it, the budget of a project as a list."""

import re
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.projects import services as project_services
from housecairn.projects.models import BudgetLine, Project
from housecairn.rooms.models import Room
from housecairn.tasks import services as task_services

pytest_plugins = ("tests.rooms_fixtures", "tests.projects_fixtures")
pytestmark = pytest.mark.django_db


def costs(home: Home) -> str:
    return reverse("budget:overview", kwargs={"home_id": home.id})


def left_of(html: str) -> str:
    """The figure after the first 'Left' label of the page."""
    match = re.search(r"<dt>Left</dt><dd>(.*?)</dd>", html, re.S)
    assert match, "no Left on the page"
    return match.group(1).strip()


class TestOneMeaningOfLeft:
    def test_the_projects_screen_and_the_costs_page_say_the_same_left(
        self, signed_in: Client, alice: User, alice_home: Home, living_room_project: Project
    ) -> None:
        year = task_services.today().year
        project_services.set_envelope(alice, alice_home, year=year, amount=Decimal("1000"))
        line = BudgetLine.objects.get(project=living_room_project, label="Painter")
        project_services.create_quote(
            alice, living_room_project, amount=Decimal("620"), status="accepted", budget_line=line
        )
        page = signed_in.get(costs(alice_home)).content.decode()
        listing = signed_in.get(
            reverse("projects:list", kwargs={"home_id": alice_home.id})
        ).content.decode()
        # 1,000 set aside, 620 committed: 380 left, on both pages (planned, 800, is not spent).
        assert left_of(page) == left_of(listing)
        assert "380.00" in left_of(page)

    def test_an_overrun_reads_the_same_on_both(
        self, signed_in: Client, alice: User, alice_home: Home, living_room_project: Project
    ) -> None:
        year = task_services.today().year
        project_services.set_envelope(alice, alice_home, year=year, amount=Decimal("500"))
        line = BudgetLine.objects.get(project=living_room_project, label="Painter")
        project_services.create_quote(
            alice, living_room_project, amount=Decimal("620"), status="accepted", budget_line=line
        )
        page = signed_in.get(costs(alice_home)).content.decode()
        listing = signed_in.get(
            reverse("projects:list", kwargs={"home_id": alice_home.id})
        ).content.decode()
        assert "Over by" in left_of(page)
        assert left_of(page) == left_of(listing)

    def test_no_envelope_no_block_on_the_projects_screen(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = signed_in.get(
            reverse("projects:list", kwargs={"home_id": alice_home.id})
        ).content.decode()
        assert 'id="envelope-title"' not in html
        assert "Set the yearly budget" in html  # a manager can still set it


class TestNothingEmpty:
    def test_a_home_with_no_figure_says_so_in_one_sentence(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(costs(alice_home)).content.decode()
        assert "Nothing to count in this year yet." in html
        assert "<table" not in html
        assert "<progress" not in html
        assert "Add a project" in html

    def test_a_reader_gets_the_sentence_and_no_button(
        self, client: Client, reader: User, alice_home: Home
    ) -> None:
        client.force_login(reader)
        html = client.get(costs(alice_home)).content.decode()
        assert "Nothing to count in this year yet." in html
        assert "Add a project" not in html
        assert "Set the yearly budget" not in html

    def test_only_the_natures_with_a_figure_are_listed(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = signed_in.get(costs(alice_home)).content.decode()
        table = html.split("By nature", 1)[1].split("</table>", 1)[0]
        assert "Materials" in table
        assert "Labour" in table
        assert "Rental" not in table
        assert "Other" not in table

    def test_the_year_by_year_table_waits_for_a_second_year(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = signed_in.get(costs(alice_home)).content.decode()
        assert "<h2>By year</h2>" not in html
        assert "Last 12 months" not in html  # no upkeep done: nothing to say

    def test_the_csv_keeps_every_nature(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        body = signed_in.get(costs(alice_home) + "?export=csv").content.decode()
        assert "rental" in body.lower()


class TestOnePage:
    def test_the_sentence_and_the_folded_detail(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        owner_room: Room,
        living_room_project: Project,
    ) -> None:
        project_services.update_project(alice, living_room_project, rooms=[owner_room])
        task_services.create_task(
            alice, alice_home, title="Clean the gutters", due_on=None, labour_budget=Decimal("80")
        )
        year = task_services.today().year
        html = signed_in.get(costs(alice_home)).content.decode()
        assert f"In {year}: €80.00 of upkeep planned, €0.00 committed or paid on projects" in html
        section = html.split("Where it goes", 1)[1]
        assert section.count("<details") >= 2  # by room, by project, folded
        for kind in ("rooms", "projects"):
            target = reverse(f"budget:{kind}", kwargs={"home_id": alice_home.id})
            assert target in section, kind
        assert "Paint the living room" in section
        assert "Living room" in section

    def test_the_sentence_in_french(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = signed_in.get(costs(alice_home), headers={"Accept-Language": "fr"}).content.decode()
        assert "d'entretien prévu" in html
        assert "engagés ou payés sur les projets" in html
        assert "<h1>Coûts</h1>" in html

    def test_an_amount_paid_without_a_quote_is_called_committed_or_paid(
        self, signed_in: Client, alice: User, alice_home: Home, living_room_project: Project
    ) -> None:
        # Paint: 350 paid with no quote counts as engaged (max of committed and paid).
        line = BudgetLine.objects.get(project=living_room_project, label="Paint")
        project_services.update_line(alice, line, paid=Decimal("350"))
        year = task_services.today().year
        url = costs(alice_home)
        html = signed_in.get(url).content.decode()
        sentence = f"In {year}: €0.00 of upkeep planned, "
        sentence += "€350.00 committed or paid on projects, €350.00 paid."
        assert sentence in html
        french = signed_in.get(url, headers={"Accept-Language": "fr"}).content.decode()
        assert "engagés ou payés sur les projets" in french

    def test_the_folded_blocks_pad_their_content(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        owner_room: Room,
        living_room_project: Project,
    ) -> None:
        project_services.update_project(alice, living_room_project, rooms=[owner_room])
        task_services.create_task(
            alice, alice_home, title="Clean the gutters", due_on=None, labour_budget=Decimal("80")
        )
        html = signed_in.get(costs(alice_home)).content.decode()
        section = html.split("Where it goes", 1)[1]
        pattern = (
            r'<details class="form-section">\s*<summary>([^<]*)</summary>'
            r"\s*<div>(.*?)</div>\s*</details>"
        )
        blocks = re.findall(pattern, section, re.S)
        # tasks.css pads `.form-section > div` only: the body must be that one child div.
        assert [title for title, _ in blocks] == ["By room", "By project", "Upkeep"]
        assert all("button" in body for _, body in blocks)

    def test_the_tables_of_the_old_tabs_still_open_and_lead_back(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        for kind in ("rooms", "projects", "tasks"):
            page = reverse(f"budget:{kind}", kwargs={"home_id": alice_home.id})
            html = signed_in.get(page).content.decode()
            assert costs(alice_home) in html, kind
            assert "Costs" in html, kind
        detail = reverse("budget:room", kwargs={"home_id": alice_home.id, "room_id": owner_room.id})
        assert signed_in.get(detail).status_code == 200

    def test_a_room_of_another_home_is_not_listed(
        self,
        signed_in: Client,
        alice_home: Home,
        living_room_project: Project,
        bob: User,
        bob_home: Home,
    ) -> None:
        from housecairn.rooms import services as room_services

        cellar = room_services.create_room(bob, bob_home, name="Bob's secret cellar")
        # The cellar has a cost, so only the isolation can keep it out of Alice's page.
        secret = project_services.create_project(bob, bob_home, title="Bob's secret works")
        project_services.create_line(
            bob, secret, label="Secret", nature="material", planned=Decimal("700")
        )
        project_services.update_project(bob, secret, rooms=[cellar])
        html = signed_in.get(costs(alice_home)).content.decode()
        assert "secret cellar" not in html
        assert "secret works" not in html
        assert "700.00" not in html


class TestProjectBudgetAsAList:
    def sheet(self, home: Home, project: Project) -> str:
        return reverse("projects:detail", kwargs={"home_id": home.id, "project_id": project.id})

    def test_the_lines_are_a_list_with_no_table(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = signed_in.get(self.sheet(alice_home, living_room_project)).content.decode()
        assert "<table" not in html
        budget = html.split("<h2>Budget</h2>", 1)[1].split("<h2>Quotes</h2>", 1)[0]
        assert budget.count("<li>") == 3  # two lines and the total
        assert "Planned €300.00 · paid €0.00" in budget
        assert "Planned €800.00 · paid €0.00" in budget
        assert "committed" not in budget.split("How it is counted")[0].replace(
            "Committed = accepted", ""
        )

    def test_a_committed_amount_shows_on_its_line(
        self, signed_in: Client, alice: User, alice_home: Home, living_room_project: Project
    ) -> None:
        line = BudgetLine.objects.get(project=living_room_project, label="Painter")
        project_services.create_quote(
            alice, living_room_project, amount=Decimal("620"), status="accepted", budget_line=line
        )
        html = signed_in.get(self.sheet(alice_home, living_room_project)).content.decode()
        assert "committed €620.00" in html
        assert "€180.00 left" in html  # 800 planned, 620 committed, on the total

    def test_a_reader_sees_the_lines_without_a_link_to_edit_them(
        self, client: Client, reader: User, alice_home: Home, living_room_project: Project
    ) -> None:
        client.force_login(reader)
        html = client.get(self.sheet(alice_home, living_room_project)).content.decode()
        assert "Paint" in html
        assert "/lines/" not in html.split("<h2>Budget</h2>", 1)[1].split("<h2>Quotes</h2>", 1)[0]

    def test_a_manager_edits_a_line_from_its_row(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = signed_in.get(self.sheet(alice_home, living_room_project)).content.decode()
        line = BudgetLine.objects.get(project=living_room_project, label="Paint")
        edit = reverse("projects:line-edit", kwargs={"home_id": alice_home.id, "line_id": line.id})
        assert edit in html

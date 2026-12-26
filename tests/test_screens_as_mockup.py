"""The screens the mock-up does not draw, brought to its language: Projects, a project, Costs,
Equipment and an item, Stock and a stock item (docs/screens/projects.md, project.md, costs.md,
item.md, stock.md). One main action a screen, no empty block, a list in place of a table on a
phone, the width of a computer used."""

import pathlib
import re

import pytest
from django.test import Client
from django.urls import reverse

import housecairn
from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.projects import services as project_services
from housecairn.projects.models import Project
from housecairn.reports import services as report_services
from housecairn.rooms.models import Item
from housecairn.stock.models import Article
from housecairn.tasks import services as task_services

pytest_plugins = ("tests.projects_fixtures", "tests.stock_fixtures")
pytestmark = pytest.mark.django_db

CSS = pathlib.Path(housecairn.__file__).parent / "static" / "css" / "components.css"


def page(client: Client, name: str, home: Home, query: str = "", **kwargs: object) -> str:
    return client.get(reverse(name, kwargs={"home_id": home.id, **kwargs}) + query).text


def headings(html: str) -> list[str]:
    return re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.S)


class TestTaskProgress:
    def test_it_counts_the_tasks_done_out_of_all(
        self, alice: User, alice_home: Home, living_room_project: Project
    ) -> None:
        first = task_services.create_task(alice, alice_home, title="Sand")
        second = task_services.create_task(alice, alice_home, title="Paint")
        project_services.attach_task(alice, living_room_project, first)
        project_services.attach_task(alice, living_room_project, second)
        task_services.complete(alice, task_services.open_occurrence_of(first))  # type: ignore[arg-type]
        assert project_services.task_progress([living_room_project]) == {
            living_room_project.id: (1, 2)
        }

    def test_a_project_without_a_task_is_zero_out_of_zero(
        self, living_room_project: Project
    ) -> None:
        assert project_services.task_progress([living_room_project])[living_room_project.id] == (
            0,
            0,
        )


class TestProjectList:
    def test_a_row_says_its_progress_and_what_is_planned(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        living_room_project: Project,
    ) -> None:
        task = task_services.create_task(alice, alice_home, title="Sand")
        project_services.attach_task(alice, living_room_project, task)
        html = page(signed_in, "projects:list", alice_home, "?view=ideas")
        assert "0/1" in html
        assert 'aria-label="Tasks done in this project"' in html
        assert "Planned €800.00" in html

    def test_the_secondary_actions_are_in_one_fold_and_the_add_stays_out(
        self, signed_in: Client, alice: User, alice_home: Home, living_room_project: Project
    ) -> None:
        project_services.create_project(alice, alice_home, title="Repaint the hall")
        html = page(signed_in, "projects:list", alice_home, "?view=ideas")
        fold = html[html.index('<details class="more-actions">') :].split("</details>", 1)[0]
        for label in ("Compare projects", "Set the yearly budget"):
            assert label in fold
        outside = html.replace(fold, "")
        assert "Compare projects" not in outside
        assert "Add a project" in outside

    def test_a_reader_has_no_add_and_no_budget_to_set(
        self, client: Client, reader: User, alice_home: Home, living_room_project: Project
    ) -> None:
        client.force_login(reader)
        html = page(client, "projects:list", alice_home, "?view=ideas")
        assert "Add a project" not in html
        assert "Set the yearly budget" not in html


class TestProjectSheet:
    def test_a_reader_sees_no_empty_block(
        self, client: Client, reader: User, alice_home: Home, living_room_project: Project
    ) -> None:
        client.force_login(reader)
        html = page(client, "projects:detail", alice_home, project_id=living_room_project.id)
        assert 'class="empty"' not in html
        for gone in ("Tasks", "Quotes", "Inspiration", "Photos"):
            assert gone not in headings(html)

    def test_a_member_has_plain_adds_not_dashed_blocks(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = page(signed_in, "projects:detail", alice_home, project_id=living_room_project.id)
        assert 'class="empty"' not in html
        assert html.count('class="add-link"') >= 2  # a budget line, a quote
        assert "Add a quote" in html

    def test_the_link_and_the_photo_forms_are_folded_and_take_the_plus_of_the_other_adds(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = page(signed_in, "projects:detail", alice_home, project_id=living_room_project.id)
        for label in ("Add a link", "Add a photo"):
            summary = re.search(rf'<summary class="add-link">(.*?){label}</summary>', html, re.S)
            assert summary, label
            assert 'class="icon"' in summary.group(1), label
        assert '<details class="more-actions"><summary>Add a' not in html

    def test_with_an_accepted_quote_the_reception_is_the_one_main_button(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        living_room_project: Project,
        labour_line: object,
        quote: object,
    ) -> None:
        project_services.accept_quote(alice, quote, labour_line)  # type: ignore[arg-type]
        html = page(signed_in, "projects:detail", alice_home, project_id=living_room_project.id)
        reception = re.search(r'<a class="([^"]*)"[^>]*>Record the reception of the works', html)
        assert reception
        assert "button-secondary" not in reception.group(1)
        assert "button-block" in reception.group(1)
        task = re.search(r'<summary class="([^"]*)">(.*?)Add a task to the project', html, re.S)
        assert task
        assert task.group(1) == "add-link"
        assert 'class="icon"' in task.group(2)

    def test_without_an_accepted_quote_adding_a_task_stays_the_button(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = page(signed_in, "projects:detail", alice_home, project_id=living_room_project.id)
        assert (
            '<summary class="button button-secondary button-block">Add a task to the project'
            in html
        )

    def test_the_sheet_has_two_columns_for_a_computer(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = page(signed_in, "projects:detail", alice_home, project_id=living_room_project.id)
        assert html.index('class="split-main"') < html.index("<h2>Budget</h2>")
        assert html.index("<h2>Budget</h2>") < html.index('class="split-side"')
        assert html.index('class="split-side"') < html.index("<h2>Quotes</h2>")


class TestCosts:
    def test_the_page_opens_with_two_figures_and_the_year_in_a_column(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = page(signed_in, "budget:overview", alice_home)
        assert 'class="figures"' in html
        assert 'class="split"' in html
        assert html.index('class="split-main"') < html.index('class="split-side"')

    def test_the_csv_is_a_plain_link_at_the_end(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        html = page(signed_in, "budget:overview", alice_home)
        csv = html.index("Download as CSV")
        assert 'class="add-link"' in html[csv - 400 : csv]
        assert csv > html.index("<h2>Where it goes</h2>")

    @pytest.mark.parametrize("name", ["budget:rooms", "budget:projects", "budget:tasks"])
    def test_a_table_page_uses_the_width_and_has_an_icon_title(
        self, signed_in: Client, alice_home: Home, living_room_project: Project, name: str
    ) -> None:
        html = page(signed_in, name, alice_home)
        assert 'id="results" class="wide"' in html
        assert '<span class="tile-icon">' in html

    def test_the_stylesheet_turns_a_row_of_a_table_into_a_card_of_two_columns(self) -> None:
        css = CSS.read_text(encoding="utf-8")
        stacked = css.split("@media (max-width: 55.99rem)")[1]
        assert (
            "grid-template-columns: repeat(2, minmax(0, 1fr))"
            in stacked.split(".table-stack tr {", 1)[1].split("}", 1)[0]
        )


class TestItemSheet:
    def item_page(self, client: Client, home: Home, item: Item) -> str:
        return page(client, "rooms:item-detail", home, item_id=item.id)

    def test_the_tasks_are_the_rows_of_to_do_with_their_done_button(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        task_services.create_task(alice, alice_home, title="Descale", item=owner_item)
        html = self.item_page(signed_in, alice_home, owner_item)
        assert 'class="task-list"' in html
        assert 'class="check' in html

    def test_a_reader_sees_no_empty_block_at_all(
        self, client: Client, reader: User, alice_home: Home, owner_item: Item
    ) -> None:
        client.force_login(reader)
        html = self.item_page(client, alice_home, owner_item)
        assert 'class="empty"' not in html

    def test_an_item_with_nothing_to_say_has_no_empty_details_card(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: object
    ) -> None:
        from housecairn.rooms import services as room_services

        bare = room_services.create_item(alice, owner_room, name="Lamp")  # type: ignore[arg-type]
        assert "<h2>Details</h2>" not in self.item_page(signed_in, alice_home, bare)

    def test_the_brand_makes_the_details_card_appear(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        assert "<h2>Details</h2>" in self.item_page(signed_in, alice_home, owner_item)

    def test_the_item_has_its_two_columns(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        html = self.item_page(signed_in, alice_home, owner_item)
        assert html.index('class="split-main"') < html.index('class="split-side"')


class TestStockScreens:
    def test_the_list_rows_have_an_icon_and_the_add_has_a_plus(
        self, signed_in: Client, alice_home: Home, article: Article
    ) -> None:
        html = page(signed_in, "stock:list", alice_home)
        assert 'class="icon row-icon"' in html
        assert '<span class="tile-icon">' in html

    def test_a_stock_item_without_movement_or_supplier_has_no_empty_block(
        self, client: Client, reader: User, alice_home: Home, article: Article
    ) -> None:
        client.force_login(reader)
        html = page(client, "stock:detail", alice_home, article_id=article.id)
        assert 'class="empty"' not in html
        assert "Movements" not in headings(html)
        assert "Suppliers" not in headings(html)

    def test_the_gestures_other_than_the_movement_are_in_a_fold(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        from housecairn.stock import services as stock_services

        plain = stock_services.create_article(alice, alice_home, name="Descaler")
        html = page(signed_in, "stock:detail", alice_home, article_id=plain.id)
        fold = html[html.index('<details class="more-actions">') :].split("</details>", 1)[0]
        assert "Edit the stock item" in fold
        assert "Add to To buy" in fold
        assert "Edit the stock item" not in html.replace(fold, "")


class TestPlusScreens:
    def contractor_page(self, client: Client, home: Home, contractor: object) -> str:
        return page(client, "tasks:contractor-detail", home, contractor_id=contractor.id)  # type: ignore[attr-defined]

    def test_a_contractor_has_one_button_and_the_rest_in_a_fold(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        contractor = task_services.create_contractor(
            alice, alice_home, name="Pipes and Co", trade="plumber"
        )
        html = self.contractor_page(signed_in, alice_home, contractor)
        fold = html[html.index('<details class="more-actions">') :].split("</details>", 1)[0]
        assert "Delete" in fold
        assert "Delete" not in html.replace(fold, "")
        assert 'class="button button-secondary button-block"' in html
        assert 'class="empty"' not in html

    def test_the_list_of_contractors_has_icons_and_one_add(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task_services.create_contractor(alice, alice_home, name="Pipes and Co")
        html = page(signed_in, "tasks:contractors", alice_home)
        assert 'class="icon row-icon"' in html
        assert '<span class="tile-icon">' in html

    def test_a_problem_says_its_state_in_a_pill_and_closes_from_a_fold(
        self, signed_in: Client, reader: User, alice: User, alice_home: Home
    ) -> None:
        report = report_services.create_report(reader, alice_home, title="The tap drips")
        listing = page(signed_in, "reports:list", alice_home)
        assert '<span class="pill pill-warning">Open</span>' in listing
        sheet = page(signed_in, "reports:detail", alice_home, report_id=report.id)
        fold = sheet[sheet.index('<details class="more-actions">') :].split("</details>", 1)[0]
        assert "Mark as resolved" in fold
        assert "Close without action" in fold
        outside = sheet.replace(fold, "")
        assert "Make it a task" in outside
        assert "Mark as resolved" not in outside

    def test_the_home_keeps_its_data_tools_in_folds(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = page(signed_in, "homes:detail", alice_home)
        assert "<summary>Tables for a spreadsheet</summary>" in html
        fold = html[html.rindex('<details class="more-actions">') :].split("</details>", 1)[0]
        assert "Delete this home" in fold
        assert "Archive this home" in fold
        assert "Delete this home" not in html.replace(fold, "")

    @pytest.mark.parametrize(
        "name",
        ["display-preferences", "profile", "notifications:index", "api-tokens:list"],
    )
    def test_the_pages_of_me_have_an_icon_title(self, signed_in: Client, name: str) -> None:
        html = signed_in.get(reverse(name)).text
        assert '<span class="tile-icon">' in html

    def test_a_search_result_has_the_icon_of_what_it_found(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        html = page(signed_in, "rooms:search", alice_home, "?q=boiler")
        assert 'class="icon row-icon"' in html


class TestAddLinksHaveAnIcon:
    """A plain link without an icon reads as text (primary and text colours are close): every
    add-link carries one."""

    def test_every_add_link_of_the_templates_holds_an_icon(self) -> None:
        templates = pathlib.Path(housecairn.__file__).parent / "templates"
        bare = [
            f"{path.relative_to(templates)}:{number}"
            for path in templates.rglob("*.html")
            for number, line in enumerate(path.read_text().splitlines(), 1)
            if 'class="add-link"' in line and "components/icon.html" not in line
        ]
        assert bare == []

    def test_the_csv_and_the_room_link_have_their_icon(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        csv = page(signed_in, "budget:overview", alice_home)
        assert re.search(r'class="add-link"[^>]*><svg[^>]*>.*?</svg>\s*Download as CSV', csv, re.S)

    def test_the_empty_budget_offers_its_setting_with_a_plus(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = page(signed_in, "budget:overview", alice_home)
        assert re.search(
            r'class="add-link"[^>]*><svg[^>]*>.*?</svg>\s*Set the yearly budget', html, re.S
        )


class TestClosedProblemPill:
    @pytest.mark.parametrize(
        ("resolution", "pill"), [("resolved", "pill-success"), ("no_action", "pill-ghost")]
    )
    def test_the_list_and_the_sheet_colour_a_closed_problem_alike(
        self,
        signed_in: Client,
        alice: User,
        reader: User,
        alice_home: Home,
        resolution: str,
        pill: str,
    ) -> None:
        report = report_services.create_report(reader, alice_home, title="The tap drips")
        report_services.close_report(alice, report, resolution=resolution)
        listing = page(signed_in, "reports:list", alice_home, "?show=closed")
        sheet = page(signed_in, "reports:detail", alice_home, report_id=report.id)
        assert f'<span class="pill {pill}">' in listing
        assert f'class="pill {pill}"' in sheet

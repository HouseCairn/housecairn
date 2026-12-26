"""The sheets of a room, an item and a task: what is to do first, then what describes it."""

import datetime
import re
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.projects import services as project_services
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item, Room
from housecairn.tasks import services as task_services
from housecairn.tasks.models import Task

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]


def headings(html: str) -> list[str]:
    return re.findall(r"<h2[^>]*>(.*?)</h2>", html)


def room_page(home: Home, room: Room) -> str:
    return reverse("rooms:detail", kwargs={"home_id": home.id, "room_id": room.id})


def item_page(home: Home, item: Item) -> str:
    return reverse("rooms:item-detail", kwargs={"home_id": home.id, "item_id": item.id})


class TestRoomSheet:
    def test_the_tasks_come_before_what_describes_the_room(
        self,
        signed_in: Client,
        alice_home: Home,
        owner_room: Room,
        owner_item: Item,
        owner_task: Task,
    ) -> None:
        shown = headings(signed_in.get(room_page(alice_home, owner_room)).text)
        assert shown.index("To do here") < shown.index("Items")
        # What is empty is not drawn: no photo, so no Photos block.
        assert "Photos" not in shown

    def test_the_projects_of_the_room_are_listed(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        project_services.create_project(
            alice, alice_home, title="Repaint the living room", rooms=[owner_room]
        )
        project_services.create_project(alice, alice_home, title="Elsewhere")
        page = signed_in.get(room_page(alice_home, owner_room)).text
        assert "Repaint the living room" in page
        assert "Elsewhere" not in page
        assert (
            page.index("To do here")
            < page.index("Part of the project: Repaint")
            < page.index('class="more-actions"')
        )

    def test_a_room_without_project_has_no_projects_block(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        assert "Part of the project" not in signed_in.get(room_page(alice_home, owner_room)).text

    def test_a_reader_sees_no_empty_block(
        self, client: Client, reader: User, alice_home: Home, owner_room: Room
    ) -> None:
        client.force_login(reader)
        page = client.get(room_page(alice_home, owner_room)).text
        for gone in ("To do here", "Items", "Paint and coverings", "Stock", "Photos"):
            assert gone not in headings(page)
        assert "No photo yet." not in page

    def test_a_member_has_no_empty_photo_block_but_a_way_to_add_one(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        page = signed_in.get(room_page(alice_home, owner_room)).text
        assert "Photos" not in headings(page)
        assert "No photo yet." not in page
        assert "Add a photo" in page[page.index('class="more-actions"') :]

    def test_only_the_projects_still_to_do_are_listed(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        for title, status in (
            ("Going on", "in_progress"),
            ("Finished one", "done"),
            ("Dropped one", "abandoned"),
        ):
            project = project_services.create_project(
                alice, alice_home, title=title, rooms=[owner_room]
            )
            project_services.update_project(alice, project, status=status)
        page = signed_in.get(room_page(alice_home, owner_room)).text
        assert "Going on" in page
        assert "Finished one" not in page
        assert "Dropped one" not in page

    def test_a_member_keeps_the_buttons_of_an_empty_block(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        page = signed_in.get(room_page(alice_home, owner_room)).text
        assert "To do here" in headings(page)
        assert "Add a task" in page
        assert "Add an item" in page


class TestItemSheet:
    def test_the_order_is_tasks_then_stock_then_photos_then_history(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item, owner_task: Task
    ) -> None:
        task_services.complete(alice, task_services.open_occurrence_of(owner_task))  # type: ignore[arg-type]
        shown = headings(signed_in.get(item_page(alice_home, owner_item)).text)
        assert shown.index("To do here") < shown.index("Stock items") < shown.index("Photos")
        assert shown.index("Photos") < shown.index("History")

    def test_no_history_without_a_closed_task(
        self, signed_in: Client, alice_home: Home, owner_item: Item, owner_task: Task
    ) -> None:
        assert "History" not in headings(signed_in.get(item_page(alice_home, owner_item)).text)

    def test_the_history_lists_the_done_tasks_with_their_cost(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item, owner_task: Task
    ) -> None:
        occurrence = task_services.open_occurrence_of(owner_task)
        assert occurrence is not None
        task_services.complete(alice, occurrence, actual_cost=12)  # type: ignore[arg-type]
        page = signed_in.get(item_page(alice_home, owner_item)).text
        history = page.split("<h2>History</h2>", 1)[1]
        assert "Change the smoke detector battery" in history
        assert "1 entry" in history
        assert "real cost" in history
        assert "a year" not in history

    def test_the_yearly_cost_appears_after_a_year(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item, owner_task: Task
    ) -> None:
        occurrence = task_services.open_occurrence_of(owner_task)
        assert occurrence is not None
        long_ago = datetime.date.today() - datetime.timedelta(days=800)
        task_services.complete(alice, occurrence, on=long_ago, actual_cost=100)  # type: ignore[arg-type]
        page = signed_in.get(item_page(alice_home, owner_item)).text
        assert "a year" in page.split("<h2>History</h2>", 1)[1]

    @pytest.mark.parametrize(("days", "expected"), [(730, "50.00"), (400, "91.25")])
    def test_the_yearly_average_divides_by_the_real_time_span(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        owner_task: Task,
        days: int,
        expected: str,
    ) -> None:
        occurrence = task_services.open_occurrence_of(owner_task)
        assert occurrence is not None
        long_ago = datetime.date.today() - datetime.timedelta(days=days)
        task_services.complete(alice, occurrence, on=long_ago, actual_cost=100)  # type: ignore[arg-type]
        response = signed_in.get(item_page(alice_home, owner_item))
        assert response.context["journal_per_year"] == Decimal(expected)

    def test_a_reader_sees_no_empty_photo_block(
        self, client: Client, reader: User, alice_home: Home, owner_item: Item
    ) -> None:
        client.force_login(reader)
        page = client.get(item_page(alice_home, owner_item)).text
        assert "Photos" not in headings(page)
        assert "No photo yet." not in page

    def test_a_member_has_no_empty_photo_block_but_a_way_to_add_one(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        page = signed_in.get(item_page(alice_home, owner_item)).text
        assert "Photos" in headings(page)
        assert "No photo yet." not in page
        assert "Add a photo" in page

    def test_the_history_of_another_item_is_not_shown(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        owner_room: Room,
        owner_item: Item,
        owner_task: Task,
    ) -> None:
        other = room_services.create_item(alice, owner_room, name="Dishwasher")
        task_services.complete(alice, task_services.open_occurrence_of(owner_task))  # type: ignore[arg-type]
        assert "History" not in headings(signed_in.get(item_page(alice_home, other)).text)


class TestTaskSheet:
    def test_the_project_banner_is_a_band_under_the_card(
        self, signed_in: Client, alice: User, alice_home: Home, owner_task: Task
    ) -> None:
        project = project_services.create_project(
            alice, alice_home, title="Repaint the living room"
        )
        project_services.attach_task(alice, project, owner_task)
        page = signed_in.get(
            reverse("tasks:detail", kwargs={"home_id": alice_home.id, "task_id": owner_task.id})
        ).text
        assert page.index("<h1>") < page.index('class="band"') < page.index('class="split-side"')
        assert "Part of the project" in page
        assert "Repaint the living room" in page

    def test_a_reader_sees_no_empty_block(
        self, client: Client, reader: User, alice_home: Home, owner_task: Task
    ) -> None:
        client.force_login(reader)
        page = client.get(
            reverse("tasks:detail", kwargs={"home_id": alice_home.id, "task_id": owner_task.id})
        ).text
        shown = headings(page)
        assert "What you need" not in shown
        assert "Photos and files" not in shown
        assert "Nothing needed." not in page
        assert "No file yet." not in page

    def test_a_member_has_no_empty_block_but_keeps_the_ways_to_fill_it(
        self, signed_in: Client, alice_home: Home, owner_task: Task
    ) -> None:
        page = signed_in.get(
            reverse("tasks:detail", kwargs={"home_id": alice_home.id, "task_id": owner_task.id})
        ).text
        shown = headings(page)
        assert "What you need" not in shown
        assert "Photos and files" not in shown
        assert "Nothing needed." not in page
        assert "No file yet." not in page
        assert "Add what you need" in page
        assert "Add photos or files" in page

    def test_what_you_need_comes_before_how_to_do_it(
        self, signed_in: Client, alice: User, alice_home: Home, owner_task: Task
    ) -> None:
        from housecairn.stock import services as stock_services
        from housecairn.tasks import materials

        task_services.update_task(alice, owner_task, procedure="Open the cover.")
        article = stock_services.create_article(alice, alice_home, name="Gasket", unit="piece")
        materials.add_material(alice, owner_task, article, Decimal("1"))
        shown = headings(
            signed_in.get(
                reverse("tasks:detail", kwargs={"home_id": alice_home.id, "task_id": owner_task.id})
            ).text
        )
        assert shown.index("What you need") < shown.index("How to do it")

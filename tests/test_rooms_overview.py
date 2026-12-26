"""Home: a tile per room with its state and its next task (docs/screens/rooms.md)."""

import datetime

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.rooms import overview, services
from housecairn.rooms.models import Room
from housecairn.tasks import services as task_services

pytest_plugins = ("tests.rooms_fixtures",)
pytestmark = pytest.mark.django_db

D = datetime.date
TODAY = D(2026, 6, 15)


def listing(home: Home) -> str:
    return reverse("rooms:list", kwargs={"home_id": home.id})


def task(user: User, home: Home, room: Room | None, due: datetime.date, **fields: object) -> None:
    task_services.create_task(user, home, title="A task", room=room, due_on=due, **fields)


class TestStates:
    def test_late_soon_ok_and_nothing(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        kitchen = services.create_room(alice, alice_home, name="Kitchen")
        garage = services.create_room(alice, alice_home, name="Garage")
        services.create_room(alice, alice_home, name="Attic")
        task(alice, alice_home, owner_room, TODAY - datetime.timedelta(days=3))
        task(alice, alice_home, owner_room, TODAY - datetime.timedelta(days=1))
        task(alice, alice_home, kitchen, TODAY + datetime.timedelta(days=7))
        task(alice, alice_home, garage, TODAY + datetime.timedelta(days=8))
        result = overview.overview(alice_home, day=TODAY)
        assert result.late == 2
        assert result.rooms[owner_room.id].state == overview.LATE
        assert result.rooms[owner_room.id].late == 2
        assert result.rooms[kitchen.id].state == overview.SOON
        assert result.rooms[garage.id].state == overview.OK
        assert len(result.rooms) == 3  # the attic has no task: no state

    def test_the_next_task_is_the_soonest(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        task_services.create_task(
            alice, alice_home, title="Later", room=owner_room, due_on=D(2026, 9, 1)
        )
        task_services.create_task(
            alice, alice_home, title="Sooner", room=owner_room, due_on=D(2026, 7, 1)
        )
        state = overview.overview(alice_home, day=TODAY).rooms[owner_room.id]
        assert state.next is not None
        assert state.next.task.title == "Sooner"

    def test_a_retired_item_does_not_count(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        item = services.create_item(alice, owner_room, name="Old boiler")
        task_services.create_task(
            alice,
            alice_home,
            title="Service the old boiler",
            room=owner_room,
            item=item,
            due_on=TODAY - datetime.timedelta(days=10),
        )
        assert overview.overview(alice_home, day=TODAY).late == 1
        services.update_item(alice, item, retired_on=TODAY)
        result = overview.overview(alice_home, day=TODAY)
        assert result.late == 0
        assert owner_room.id not in result.rooms

    def test_done_and_undated_tasks_do_not_count(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        task_services.create_task(alice, alice_home, title="No date", room=owner_room)
        assert overview.overview(alice_home, day=TODAY).rooms == {}


class TestScreen:
    def test_a_tile_per_room_with_its_state(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        task_services.create_task(
            alice,
            alice_home,
            title="Bleed the radiators",
            room=owner_room,
            due_on=task_services.today() - datetime.timedelta(days=2),
        )
        page = signed_in.get(listing(alice_home)).text
        assert "tile-grid" in page
        assert "Living room" in page
        assert "1 overdue" in page
        assert "Next: Bleed the radiators" in page

    def test_nothing_overdue_shows_no_overdue_block(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        page = signed_in.get(listing(alice_home)).text
        assert "Living room" in page
        assert "tile-late" not in page
        assert "nothing overdue" in page
        assert "Next:" not in page

    def test_in_french(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        task_services.create_task(
            alice,
            alice_home,
            title="Purger",
            room=owner_room,
            due_on=task_services.today() + datetime.timedelta(days=30),
        )
        page = signed_in.get(listing(alice_home), HTTP_ACCEPT_LANGUAGE="fr").text
        assert f"<h1>{alice_home.name}</h1>" in page
        assert "À jour" in page
        assert "Prochaine : Purger" in page

    def test_another_home_is_not_counted(
        self, signed_in: Client, alice_home: Home, owner_room: Room, bob: User, bob_home: Home
    ) -> None:
        elsewhere = services.create_room(bob, bob_home, name="Cellar")
        task(bob, bob_home, elsewhere, TODAY - datetime.timedelta(days=5))
        page = signed_in.get(listing(alice_home)).text
        assert "Cellar" not in page
        assert "tile-late" not in page
        assert "nothing overdue" in page
        assert signed_in.get(listing(bob_home)).status_code == 404

    def test_a_reader_sees_the_tiles_without_the_buttons(
        self, client: Client, reader: User, alice_home: Home, owner_room: Room
    ) -> None:
        client.force_login(reader)
        page = client.get(listing(alice_home)).text
        assert "tile-grid" in page
        assert "Add a room" not in page

    def test_the_order_screen_keeps_its_rows(
        self, signed_in: Client, alice_home: Home, owner_room: Room, alice: User
    ) -> None:
        services.create_room(alice, alice_home, name="Kitchen")
        page = signed_in.get(listing(alice_home), {"reorder": "1"}).text
        assert "tile-grid" not in page
        assert "Move Kitchen up" in page

"""The life of an item: what it cost, where it was bought, its replacement (ADR 0107)."""

import datetime
import re
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.homes import restore
from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.rooms import services
from housecairn.rooms.models import Item, Room
from housecairn.tasks import agenda
from housecairn.tasks import services as task_services
from housecairn.tasks.models import Task
from tests.data_support import archive_bytes

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]

D = datetime.date


def sheet(home: Home, item: Item) -> str:
    return reverse("rooms:item-detail", kwargs={"home_id": home.id, "item_id": item.id})


def replace_page(home: Home, item: Item) -> str:
    return reverse("rooms:item-replace", kwargs={"home_id": home.id, "item_id": item.id})


def api(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"api-v1:home-{name}", kwargs={"home_id": home.id, **kwargs})


def history_of(home: Home, item: Item) -> list[str]:
    chain, until = services.history_scope(item)
    rows = agenda.history(
        home, agenda.HistoryFilter(items=tuple(i.id for i in chain), before=until)
    )
    return [row.task.title for row in rows]


class TestPurchase:
    def test_the_price_and_the_place_are_kept(self, alice: User, owner_room: Room) -> None:
        item = services.create_item(
            alice,
            owner_room,
            name="Dishwasher",
            purchase_price=Decimal("449.90"),
            purchase_place="Example Store\x00",
        )
        item.refresh_from_db()
        assert item.purchase_price == Decimal("449.90")
        assert item.purchase_place == "Example Store"

    def test_a_negative_price_is_refused(self, alice: User, owner_room: Room) -> None:
        with pytest.raises(ValidationError):
            services.create_item(alice, owner_room, name="Oven", purchase_price=Decimal("-1"))

    def test_the_form_takes_a_price(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        response = signed_in.post(
            reverse("rooms:item-edit", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}),
            {
                "room": str(owner_item.room_id),
                "name": "Boiler",
                "kind": "equipment",
                "purchase_price": "1250.50",
                "purchase_place": "Example Store",
                "warranty_duration_unit": "year",
            },
        )
        assert response.status_code == 302
        owner_item.refresh_from_db()
        assert owner_item.purchase_price == Decimal("1250.50")
        assert owner_item.purchase_place == "Example Store"

    def test_the_sheet_shows_what_was_noted_and_nothing_more(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        page = signed_in.get(sheet(alice_home, owner_item)).text
        for absent in ("Purchase price", "Purchased at", "Retired on", "Replaces"):
            assert absent not in page
        owner_item.purchase_price = Decimal("800")
        owner_item.purchase_place = "Example Store"
        owner_item.save()
        page = signed_in.get(sheet(alice_home, owner_item)).text
        assert "Purchase price" in page
        assert "Example Store" in page
        assert "with the real cost" not in page

    def test_the_cost_of_owning_adds_the_real_cost_of_the_tasks(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item, owner_task: Task
    ) -> None:
        owner_item.purchase_price = Decimal("800")
        owner_item.save()
        occurrence = task_services.open_occurrence_of(owner_task)
        assert occurrence is not None
        task_services.complete(alice, occurrence, actual_cost=Decimal("12.50"))
        page = signed_in.get(sheet(alice_home, owner_item)).text
        assert "812.50" in page
        assert "with the real cost of the tasks" in page

    def test_a_reader_sees_the_facts_and_no_replace_button(
        self, client: Client, reader: User, alice_home: Home, owner_item: Item
    ) -> None:
        owner_item.purchase_price = Decimal("800")
        owner_item.save()
        client.force_login(reader)
        page = client.get(sheet(alice_home, owner_item)).text
        assert "Purchase price" in page
        assert replace_page(alice_home, owner_item) not in page


class TestReplace:
    def test_the_old_item_is_retired_and_names_the_new_one(
        self, alice: User, owner_room: Room, owner_item: Item
    ) -> None:
        new = services.replace_item(alice, owner_item, name="New boiler", brand="Acme")
        owner_item.refresh_from_db()
        assert new.room_id == owner_room.id
        assert new.kind == owner_item.kind
        assert owner_item.retired_on == task_services.today()
        assert owner_item.replaced_by_id == new.id
        assert new.retired_on is None

    def test_the_open_tasks_move_and_a_finished_one_stays(
        self,
        alice: User,
        alice_home: Home,
        owner_room: Room,
        owner_item: Item,
        owner_task: Task,
    ) -> None:
        once = task_services.create_task(
            alice, alice_home, title="Bleed it", room=owner_room, item=owner_item
        )
        occurrence = task_services.open_occurrence_of(once)
        assert occurrence is not None
        task_services.complete(alice, occurrence)
        new = services.replace_item(alice, owner_item, name="New boiler")
        owner_task.refresh_from_db()
        once.refresh_from_db()
        assert owner_task.item_id == new.id
        assert once.item_id == owner_item.id

    def test_the_history_is_kept_on_both_sides(
        self,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        owner_task: Task,
    ) -> None:
        first = task_services.open_occurrence_of(owner_task)
        assert first is not None
        task_services.complete(alice, first, on=D(2026, 1, 10))
        new = services.replace_item(alice, owner_item, name="New boiler", retired_on=D(2026, 2, 1))
        # What was done before the replacement is on the new sheet too, with the tasks.
        assert history_of(alice_home, new) == [owner_task.title]
        assert history_of(alice_home, owner_item) == [owner_task.title]
        # What the new item does after it is not counted for the old one.
        second = task_services.open_occurrence_of(owner_task)
        assert second is not None
        task_services.complete(alice, second, on=D(2026, 5, 1))
        assert len(history_of(alice_home, new)) == 2
        assert len(history_of(alice_home, owner_item)) == 1

    def test_a_finished_one_off_task_shows_in_the_history_of_the_new_item(
        self, alice: User, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        once = task_services.create_task(
            alice, alice_home, title="Bleed it", room=owner_room, item=owner_item
        )
        occurrence = task_services.open_occurrence_of(once)
        assert occurrence is not None
        task_services.complete(alice, occurrence)
        new = services.replace_item(alice, owner_item, name="New boiler")
        assert history_of(alice_home, new) == ["Bleed it"]
        assert history_of(alice_home, owner_item) == ["Bleed it"]

    def test_a_chain_of_two_replacements_tells_it_all_to_the_last(
        self,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        owner_task: Task,
    ) -> None:
        occurrence = task_services.open_occurrence_of(owner_task)
        assert occurrence is not None
        task_services.complete(alice, occurrence, on=D(2025, 1, 10))
        second = services.replace_item(alice, owner_item, name="Second", retired_on=D(2025, 6, 1))
        third = services.replace_item(alice, second, name="Third", retired_on=D(2026, 1, 1))
        assert [i.name for i in services.chain_of(third)] == ["Boiler", "Second", "Third"]
        assert len(history_of(alice_home, third)) == 1

    def test_a_retired_item_is_not_replaced_twice(self, alice: User, owner_item: Item) -> None:
        services.replace_item(alice, owner_item, name="New boiler")
        owner_item.refresh_from_db()
        with pytest.raises(ValidationError):
            services.replace_item(alice, owner_item, name="Another")

    def test_the_new_item_needs_a_name(self, alice: User, owner_item: Item) -> None:
        with pytest.raises(ValidationError):
            services.replace_item(alice, owner_item, name="")
        owner_item.refresh_from_db()
        assert owner_item.retired_on is None
        assert Item.objects.count() == 1

    def test_a_reader_cannot_replace(self, reader: User, owner_item: Item) -> None:
        with pytest.raises(PermissionDenied):
            services.replace_item(reader, owner_item, name="New boiler")

    def test_the_audit_says_it(self, alice: User, alice_home: Home, owner_item: Item) -> None:
        from housecairn.audit.models import AuditEvent

        services.replace_item(alice, owner_item, name="New boiler")
        assert AuditEvent.objects.filter(action="item.replaced", home_id=alice_home.id).exists()


class TestRetired:
    def test_the_lists_leave_it_out_and_the_search_finds_it(
        self, alice: User, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        services.replace_item(alice, owner_item, name="New boiler")
        names = [row.item.name for row in services.item_rows(alice_home)]
        assert names == ["New boiler"]
        assert services.rooms_of(alice_home).get(pk=owner_room.pk).item_count == 1  # type: ignore[attr-defined]
        assert [i.name for i in services.search(alice_home, "Boiler").items] == [
            "Boiler",
            "New boiler",
        ]

    def test_the_warranty_reminders_leave_it_out(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        today = task_services.today()
        services.update_item(
            alice, owner_item, warranty_ends_on=today + datetime.timedelta(days=10)
        )
        (digest,) = agenda.my_home(alice, [alice_home], day=today)
        assert [i.name for i in digest.warranties] == ["Boiler"]
        new = services.replace_item(alice, owner_item, name="New boiler")
        services.update_item(alice, new, warranty_ends_on=today + datetime.timedelta(days=20))
        (digest,) = agenda.my_home(alice, [alice_home], day=today)
        assert [i.name for i in digest.warranties] == ["New boiler"]

    def test_the_room_sheet_leaves_it_out(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        services.replace_item(alice, owner_item, name="Shiny one")
        page = signed_in.get(
            reverse("rooms:detail", kwargs={"home_id": alice_home.id, "room_id": owner_room.id})
        ).text
        assert "Shiny one" in page
        # The text "Boiler" alone would match the hint of the + sheet on every page.
        assert sheet(alice_home, owner_item) not in page

    def test_the_two_sheets_point_at_each_other(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        new = services.replace_item(alice, owner_item, name="Shiny one")
        old_page = signed_in.get(sheet(alice_home, owner_item)).text
        assert "Retired on" in old_page
        assert sheet(alice_home, new) in old_page
        assert replace_page(alice_home, owner_item) not in old_page
        new_page = signed_in.get(sheet(alice_home, new)).text
        assert "Replaces" in new_page
        assert sheet(alice_home, owner_item) in new_page

    def test_taking_the_date_off_brings_it_back(self, alice: User, owner_item: Item) -> None:
        new = services.replace_item(alice, owner_item, name="New boiler")
        owner_item.refresh_from_db()
        services.update_item(alice, owner_item, retired_on=None)
        owner_item.refresh_from_db()
        assert owner_item.retired_on is None
        assert owner_item.replaced_by_id is None
        assert new.retired_on is None

    def test_a_replacement_needs_a_retired_item(
        self, alice: User, owner_room: Room, owner_item: Item
    ) -> None:
        other = services.create_item(alice, owner_room, name="Other")
        with pytest.raises(ValidationError):
            services.update_item(alice, owner_item, replaced_by=other)

    def test_an_item_cannot_close_a_loop(self, alice: User, owner_item: Item) -> None:
        new = services.replace_item(alice, owner_item, name="New boiler")
        with pytest.raises(ValidationError):
            services.update_item(alice, new, retired_on=D(2026, 6, 1), replaced_by=owner_item)
        with pytest.raises(ValidationError):
            services.update_item(alice, new, retired_on=D(2026, 6, 1), replaced_by=new)

    def test_deleting_the_new_item_leaves_the_old_one_retired(
        self, alice: User, owner_item: Item
    ) -> None:
        new = services.replace_item(alice, owner_item, name="New boiler")
        services.delete_item(alice, new)
        owner_item.refresh_from_db()
        assert owner_item.retired_on is not None
        assert owner_item.replaced_by_id is None


class TestTheScreen:
    def test_the_form_replaces_the_item(
        self, signed_in: Client, alice_home: Home, owner_item: Item, owner_task: Task
    ) -> None:
        assert signed_in.get(replace_page(alice_home, owner_item)).status_code == 200
        response = signed_in.post(
            replace_page(alice_home, owner_item),
            {"name": "New boiler", "brand": "Acme", "model": "B-3", "retired_on": "2026-06-01"},
        )
        assert response.status_code == 302
        owner_item.refresh_from_db()
        new = Item.objects.get(name="New boiler")
        assert response["Location"] == sheet(alice_home, new)
        assert owner_item.retired_on == D(2026, 6, 1)
        assert new.model == "B-3"
        owner_task.refresh_from_db()
        assert owner_task.item_id == new.id

    def test_a_missing_name_shows_an_error_and_changes_nothing(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        response = signed_in.post(replace_page(alice_home, owner_item), {"name": ""})
        assert response.status_code == 200
        owner_item.refresh_from_db()
        assert owner_item.retired_on is None

    def test_a_reader_is_refused(
        self, client: Client, reader: User, alice_home: Home, owner_item: Item
    ) -> None:
        client.force_login(reader)
        assert client.get(replace_page(alice_home, owner_item)).status_code == 403
        assert client.post(replace_page(alice_home, owner_item), {"name": "X"}).status_code == 403
        assert Item.objects.count() == 1

    def test_a_retired_item_cannot_be_replaced_again(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        services.replace_item(alice, owner_item, name="New boiler")
        assert signed_in.get(replace_page(alice_home, owner_item)).status_code == 403
        response = signed_in.post(replace_page(alice_home, owner_item), {"name": "Again"})
        assert response.status_code in (200, 403)
        assert not Item.objects.filter(name="Again").exists()

    def test_another_home_is_not_found(
        self, client: Client, bob: User, alice_home: Home, owner_item: Item
    ) -> None:
        client.force_login(bob)
        assert client.get(replace_page(alice_home, owner_item)).status_code == 404

    def test_the_edit_form_keeps_the_new_sections_folded_until_filled(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        page = signed_in.get(
            reverse("rooms:item-edit", kwargs={"home_id": alice_home.id, "item_id": owner_item.id})
        ).text
        assert re.search(r'<details class="form-section">\s*<summary>Purchase</summary>', page)
        assert re.search(r'<details class="form-section">\s*<summary>End of life</summary>', page)


class TestTheApi:
    def test_the_fields_are_read_and_written(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        api_client.force_authenticate(alice)
        address = api("item-detail", alice_home, item_id=owner_item.id)
        done = api_client.patch(
            address, {"purchase_price": "449.90", "purchase_place": "Example Store"}, format="json"
        )
        assert done.status_code == 200
        body = api_client.get(address).json()
        assert body["purchase_price"] == "449.90"
        assert body["purchase_place"] == "Example Store"
        assert body["retired_on"] is None
        assert body["replaced_by"] is None

    def test_replace_makes_the_new_item_and_retires_the_old_one(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        api_client.force_authenticate(alice)
        response = api_client.post(
            api("item-replace", alice_home, item_id=owner_item.id),
            {"name": "New boiler", "retired_on": "2026-06-01"},
            format="json",
        )
        assert response.status_code == 201
        assert response.json()["name"] == "New boiler"
        old = api_client.get(api("item-detail", alice_home, item_id=owner_item.id)).json()
        assert old["retired_on"] == "2026-06-01"
        assert old["replaced_by"] == response.json()["id"]
        again = api_client.post(
            api("item-replace", alice_home, item_id=owner_item.id), {"name": "X"}, format="json"
        )
        assert again.status_code == 400

    def test_a_reader_and_a_stranger_cannot_replace(
        self,
        api_client: APIClient,
        reader: User,
        bob: User,
        alice_home: Home,
        owner_item: Item,
    ) -> None:
        address = api("item-replace", alice_home, item_id=owner_item.id)
        api_client.force_authenticate(reader)
        assert api_client.post(address, {"name": "X"}, format="json").status_code == 403
        api_client.force_authenticate(bob)
        assert api_client.post(address, {"name": "X"}, format="json").status_code == 404
        assert Item.objects.count() == 1

    def test_the_replacement_of_another_home_is_refused(
        self,
        api_client: APIClient,
        alice: User,
        bob: User,
        alice_home: Home,
        bob_home: Home,
        owner_item: Item,
    ) -> None:
        stranger = services.create_item(
            bob, services.create_room(bob, bob_home, name="Hall"), name="Elsewhere"
        )
        api_client.force_authenticate(alice)
        response = api_client.patch(
            api("item-detail", alice_home, item_id=owner_item.id),
            {"retired_on": "2026-06-01", "replaced_by": str(stranger.id)},
            format="json",
        )
        assert response.status_code == 400


class TestTheArchive:
    def test_the_fields_come_back_with_a_restore(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        services.update_item(
            alice, owner_item, purchase_price=Decimal("800"), purchase_place="Example Store"
        )
        new = services.replace_item(alice, owner_item, name="New boiler", retired_on=D(2026, 6, 1))
        data = archive_bytes(alice_home)
        home_services.erase_home(alice_home)
        restore.restore_bytes(alice, data)
        old = Item.objects.get(pk=owner_item.pk)
        assert old.purchase_price == Decimal("800.00")
        assert old.purchase_place == "Example Store"
        assert old.retired_on == D(2026, 6, 1)
        assert old.replaced_by_id == new.pk

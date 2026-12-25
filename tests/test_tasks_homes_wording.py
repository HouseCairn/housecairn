"""The words of tasks, homes, the household, import and labels (design/patterns.md, Words; lot T4).

A page opens on its title, a field has a few words of help or none, a state is shown rather than
explained (the hemisphere under a season, with where to change it), the detail of a rule is folded,
and an empty list says what to do with the button that does it.
"""

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.rooms.models import Item

pytest_plugins = ("tests.rooms_fixtures",)
pytestmark = pytest.mark.django_db


def get(client: Client, name: str, **kwargs: object) -> str:
    response = client.get(reverse(name, kwargs=kwargs), HTTP_ACCEPT_LANGUAGE="en")
    assert response.status_code == 200
    return response.content.decode()


class TestTasks:
    @pytest.mark.parametrize("form", ["tasks:create", "projects:create"])
    def test_a_season_shows_the_hemisphere_and_where_to_change_it(
        self, signed_in: Client, alice_home: Home, form: str
    ) -> None:
        html = get(signed_in, form, home_id=alice_home.id)
        edit = reverse("homes:edit", kwargs={"home_id": alice_home.id})
        assert (
            f'Northern hemisphere · <a href="{edit}" target="_blank" rel="noopener">Change'
            '<span class="sr-only"> (opens in a new tab)</span></a>' in html
        )
        assert "The season follows the hemisphere" not in html

    def test_the_things_added_in_place_say_where_they_go(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "tasks:create", home_id=alice_home.id)
        assert "Added to the home with the task." in html
        assert "Added to the room above with the task. Fill in its details later." in html
        assert "Added to the home with the task. Fill in its details later." in html
        assert "Added to the stock with the task. Fill in its details later." in html
        assert "Only used with Add" not in html
        assert "changing one changes the other" not in html

    def test_the_item_form_says_the_same_of_a_new_contractor(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "rooms:item-add", home_id=alice_home.id)
        assert "Added to the home with the item. Fill in its details later." in html
        assert "Only used with Add" not in html

    def test_add_from_a_template_says_what_to_do(self, signed_in: Client, alice_home: Home) -> None:
        html = get(signed_in, "tasks:templates", home_id=alice_home.id)
        assert "Tick the tasks to add. You can edit them later." in html
        assert "Common tasks of a home" not in html
        assert "Optional." in html
        assert "Left empty, the tasks have no date" not in html

    def test_the_display_preferences_open_on_their_title(self, signed_in: Client) -> None:
        html = get(signed_in, "display-preferences")
        assert "Only for you." in html
        assert "Other people of your homes keep their own" not in html
        assert "Applies to every page you open" not in html


class TestHomes:
    def test_the_home_form_holds_a_few_words(self, signed_in: Client) -> None:
        # The one-page form stays for the example home of the guide; a new home starts with
        # the first use in three steps, which keeps the same help (docs/adr/0103).
        start = get(signed_in, "homes:start")
        assert "Sets when seasons start." in start
        response = signed_in.get(reverse("homes:create") + "?guide=1", HTTP_ACCEPT_LANGUAGE="en")
        html = response.content.decode()
        assert "Sets when seasons start." in html
        assert "Adds their usual upkeep tasks." in html
        for gone in (
            "Each home has its own rooms",
            "ISO 4217 code of the currency",
            "spring in the north starts in March",
            "Each one checked adds",
        ):
            assert gone not in html, gone

    def test_the_home_page_shows_no_explanation(self, signed_in: Client, alice_home: Home) -> None:
        html = get(signed_in, "homes:detail", home_id=alice_home.id)
        assert "Name, currency and hemisphere" in html
        assert "The hemisphere decides" not in html
        assert "Everything, in an open format." in html

    def test_an_archived_home_says_it_as_everywhere(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        home_services.archive_home(alice, alice_home)
        html = get(signed_in, "homes:detail", home_id=alice_home.id)
        assert "This home is archived, so it is read only. A manager can bring it back." in html
        assert "calendar feeds are empty" not in html

    def test_archiving_and_deleting_ask_in_two_sentences(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        archive = get(signed_in, "homes:archive", home_id=alice_home.id)
        assert "will be hidden from Today and send no reminders." in archive
        assert "calendar feeds" not in archive
        delete = get(signed_in, "homes:delete", home_id=alice_home.id)
        assert "and everything in it will be deleted for its only member." in delete
        assert "This cannot be undone." in delete

    def test_the_household_folds_what_counts_as_a_second_factor(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "homes:household", home_id=alice_home.id)
        assert "Members without a second factor lose access." in html
        details = html.split('<details class="help-details">', 1)[1].split("</details>", 1)[0]
        assert "What counts as a second factor" in details
        assert "Recovery codes alone do not count." in details
        assert "You'll get a one-time link, valid 7 days." in html
        assert "does not send email" not in html

    def test_import_and_restore_open_on_one_line(self, signed_in: Client, alice_home: Home) -> None:
        html = get(signed_in, "homes:import", home_id=alice_home.id)
        assert "CSV files, as exported. You'll check every row before import." in html
        assert "separated by commas" not in html
        restore = get(signed_in, "homes:restore")
        assert "The archive becomes a new home that you manage." in restore
        assert "new identifiers for everything it holds" not in restore

    def test_the_audit_log_opens_on_one_line(self, signed_in: Client, alice_home: Home) -> None:
        html = get(signed_in, "homes:audit", home_id=alice_home.id)
        assert "Who did what in this home, and when. Only managers see it." in html
        assert "holds no note, cost, file or procedure" not in html


class TestLabels:
    def test_the_page_says_what_to_do_in_one_line(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        html = get(signed_in, "labels:list", home_id=alice_home.id)
        assert "Tick, choose a layout, print." in html
        assert "Scanning a sticker opens" not in html

    def test_nothing_to_label_offers_a_room(self, signed_in: Client, alice_home: Home) -> None:
        html = get(signed_in, "labels:list", home_id=alice_home.id)
        assert "Nothing to label yet." in html
        assert "add rooms, items or stock items first" not in html
        create = reverse("rooms:create", kwargs={"home_id": alice_home.id})
        assert f'href="{create}' in html
        assert "Add a room" in html

    def test_a_reader_gets_no_button(self, client: Client, reader: User, alice_home: Home) -> None:
        client.force_login(reader)
        html = get(client, "labels:list", home_id=alice_home.id)
        assert "Nothing to label yet." in html
        assert reverse("rooms:create", kwargs={"home_id": alice_home.id}) not in html

"""The words of the room, item and stock forms (design/patterns.md, Words; lot T2 of the audit).

An example goes in the field rather than in a sentence under it, the optional parts of the item
form are folded until they hold something, a help line stays tied to its field for a screen
reader, and the paint left over offers to add the stock item it needs.
"""

import re
from html.parser import HTMLParser
from urllib.parse import unquote

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.homes.models import Home
from housecairn.rooms.models import Item, Room
from housecairn.stock.models import Article

pytest_plugins = ("tests.rooms_fixtures", "tests.stock_fixtures")
pytestmark = pytest.mark.django_db


class _Page(HTMLParser):
    """The attributes of every start tag, the ids, and the `details` with their summary."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.details: list[tuple[str, bool]] = []
        self._in_summary = False
        self._open_details: list[bool] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if tag == "details":
            self._open_details.append("open" in attributes)
        if tag == "summary":
            self._in_summary = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "summary":
            self._in_summary = False

    def handle_data(self, data: str) -> None:
        if self._in_summary and data.strip() and self._open_details:
            self.details.append((data.strip(), self._open_details.pop()))

    def ids(self) -> set[str]:
        return {a["id"] for _tag, a in self.tags if a.get("id")}

    def field(self, name: str) -> dict[str, str | None]:
        return next(a for tag, a in self.tags if a.get("name") == name and tag != "div")


def page(client: Client, address: str, language: str = "en") -> tuple[str, _Page]:
    response = client.get(address, HTTP_ACCEPT_LANGUAGE=language)
    assert response.status_code == 200
    parsed = _Page()
    parsed.feed(response.text)
    return response.text, parsed


def memory_url(home: Home, room: Room) -> str:
    return reverse("rooms:memory", kwargs={"home_id": home.id, "room_id": room.id})


@pytest.mark.parametrize(
    ("language", "colour", "notes"),
    [
        ("en", "e.g. warm white", "e.g. water pipe along the north wall, 30 cm up"),
        ("fr", "ex. blanc chaud", "ex. tuyau d'eau le long du mur nord, à 30 cm"),
    ],
)
def test_the_room_memory_shows_examples_in_its_fields(
    signed_in: Client, alice_home: Home, owner_room: Room, language: str, colour: str, notes: str
) -> None:
    text, parsed = page(signed_in, memory_url(alice_home, owner_room), language)
    assert parsed.field("paint_colour")["placeholder"] == colour
    assert parsed.field("memory_notes")["placeholder"] == notes
    assert "Example:" not in text
    assert "Exemple :" not in text


def test_the_paint_left_over_links_to_a_new_stock_item_and_back(
    signed_in: Client, alice_home: Home, owner_room: Room
) -> None:
    address = memory_url(alice_home, owner_room)
    _text, parsed = page(signed_in, address)
    create = reverse("stock:create", kwargs={"home_id": alice_home.id})
    links = [a["href"] or "" for tag, a in parsed.tags if tag == "a"]
    assert any(link.startswith(create + "?next=") and address in unquote(link) for link in links)


def test_every_help_line_of_the_memory_is_tied_to_its_field(
    signed_in: Client, alice_home: Home, owner_room: Room
) -> None:
    _text, parsed = page(signed_in, memory_url(alice_home, owner_room))
    described = [a["aria-describedby"] for _tag, a in parsed.tags if a.get("aria-describedby")]
    assert described  # the reference, the batch and the paint left over have a help line
    for value in described:
        for identifier in (value or "").split():
            assert identifier in parsed.ids()


def test_the_optional_parts_of_a_new_item_are_folded(
    signed_in: Client, alice_home: Home, owner_room: Room
) -> None:
    address = reverse(
        "rooms:item-create", kwargs={"home_id": alice_home.id, "room_id": owner_room.id}
    )
    _text, parsed = page(signed_in, address)
    assert parsed.details == [
        ("Purchase", False),
        ("Manufacturer's warranty", False),
        ("Maintenance contract", False),
        ("End of life", False),
        ("Links and notes", False),
    ]


@pytest.mark.parametrize(
    ("values", "opened"),
    [
        ({"warranty_duration": 2}, "Manufacturer's warranty"),
        ({"contract_number": "C-1"}, "Maintenance contract"),
        ({"notes": "Serviced in May"}, "Links and notes"),
    ],
)
def test_a_part_of_the_item_form_opens_when_it_holds_something(
    signed_in: Client, alice_home: Home, owner_item: Item, values: dict[str, object], opened: str
) -> None:
    Item.objects.filter(pk=owner_item.pk).update(**values)
    address = reverse(
        "rooms:item-edit", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
    )
    _text, parsed = page(signed_in, address)
    assert [summary for summary, is_open in parsed.details if is_open] == [opened]


def test_the_warranty_opens_on_an_error_of_its_unit_alone(
    signed_in: Client, alice_home: Home, owner_room: Room
) -> None:
    # Only the unit is wrong, and it is not a value that opens the part by itself: the part
    # must open on the error, or the person sees an error she cannot find.
    address = reverse(
        "rooms:item-create", kwargs={"home_id": alice_home.id, "room_id": owner_room.id}
    )
    response = signed_in.post(
        address,
        {
            "name": "Boiler",
            "kind": "equipment",
            "room": str(owner_room.id),
            "warranty_duration_unit": "fortnight",
        },
        HTTP_ACCEPT_LANGUAGE="en",
    )
    assert response.status_code == 200
    assert response.context["form"].errors.keys() == {"warranty_duration_unit"}
    parsed = _Page()
    parsed.feed(response.text)
    assert [summary for summary, is_open in parsed.details if is_open] == [
        "Manufacturer's warranty"
    ]


def test_which_unit_shows_with_the_unit_other_only(
    signed_in: Client, alice_home: Home, article: Article
) -> None:
    address = reverse("stock:edit", kwargs={"home_id": alice_home.id, "article_id": article.id})
    text, parsed = page(signed_in, address)
    assert re.search(
        r'<div data-shown-when="unit=other">\s*<p>[^<]*<label[^>]*>[^<]*</label>'
        r'<input[^>]*name="unit_other"',
        text,
        re.S,
    )
    assert any(
        tag == "script" and (a.get("src") or "").endswith("task-form.js") for tag, a in parsed.tags
    )
    # The threshold says its consequence in a few words, tied to the box.
    threshold = parsed.field("threshold")
    assert threshold["aria-describedby"] in parsed.ids()
    assert "Goes to To buy at or below this quantity." in text

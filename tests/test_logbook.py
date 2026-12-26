"""The logbook of a home as one PDF: its uses, what it leaves out, who makes it (ADR 0112)."""

import datetime
import re
import time
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import translation
from reportlab.platypus import Flowable, KeepTogether, Paragraph, Table

from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent
from housecairn.homes import services as home_services
from housecairn.homes.models import Diagnostic, Home, Role
from housecairn.logbook import content, pdf
from housecairn.logbook.content import Options
from housecairn.logbook.usages import BLOCKS, Damage, Usage
from housecairn.projects import services as project_services
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item, Room
from housecairn.tasks import services as task_services
from housecairn.tasks.models import Occurrence, Task
from tests.example_support import make_example
from tests.rooms_support import image_bytes, upload

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]

TODAY = datetime.date(2026, 6, 15)
D = datetime.date
HOSTILE = '<img src="/etc/passwd"/><a href="javascript:alert(1)">x</a><font size=200>big<b'
PDF_FILE = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def url(home: Home, **query: str) -> str:
    address = reverse("logbook:make", kwargs={"home_id": home.id})
    if query:
        address += "?" + "&".join(f"{key}={value}" for key, value in query.items())
    return address


def logged(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


def make(client: Client, home: Home, **fields: Any) -> Any:
    return client.post(url(home), {"usage": "sale", **fields})


def texts(flow: list[Flowable]) -> Iterator[str]:
    """The plain text of every paragraph set on the pages, tables included."""
    for flowable in flow:
        if isinstance(flowable, Paragraph):
            yield flowable.getPlainText()
        elif isinstance(flowable, KeepTogether):
            yield from texts(flowable._content)
        elif isinstance(flowable, Table):
            for row in flowable._cellvalues:
                for cell in row:
                    yield from texts(cell if isinstance(cell, list) else [cell])


def words(logbook: content.Logbook) -> str:
    return "\n".join(texts(pdf.story(logbook)))


def build(home: Home, usage: str = Usage.SALE, **options: Any) -> content.Logbook:
    return content.build(home, Options(usage=usage, **options), TODAY)


@pytest.fixture
def full_home(alice: User, alice_home: Home, owner_room: Room, owner_item: Item) -> Home:
    """A home with something personal in every block."""
    home_services.update_home(
        alice,
        alice_home,
        dwelling="house",
        built_year=1987,
        heating="pellets",
        water_shutoff="Under the stairs",
        emergency_notes="Alarm code 4321",
    )
    alice_home.refresh_from_db()
    owner_item.serial_number = "SN-998877"
    owner_item.purchase_price = Decimal("1250.00")
    owner_item.purchased_on = D(2024, 3, 1)
    owner_item.save()
    contractor = task_services.create_contractor(
        alice, alice_home, name="Dupont Plumbing", trade="plumber", phone="+33 1 23 45 67 89"
    )
    task = task_services.create_task(
        alice,
        alice_home,
        title="Service the boiler",
        room=owner_room,
        item=owner_item,
        due_on=D(2026, 1, 10),
        contractor=contractor,
    )
    occurrence = task_services.open_occurrence_of(task)
    assert occurrence is not None
    task_services.complete(alice, occurrence, on=D(2026, 1, 12), actual_cost=Decimal("95.00"))
    task_services.add_attachment(
        alice,
        None,
        item=owner_item,
        upload=SimpleUploadedFile("invoice-dupont.pdf", PDF_FILE, "application/pdf"),
        name="Invoice Dupont 2024",
        kind="invoice",
    )
    room_services.add_photo(alice, item=owner_item, upload=upload(image_bytes()), caption="Front")
    Diagnostic.objects.create(home=alice_home, kind="dpe", done_on=D(2025, 5, 1), result="C")
    project = project_services.create_project(alice, alice_home, title="New roof")
    project_services.receive_works(
        alice, project, received_on=D(2025, 9, 1), insurer="Mutual Insurer", terms=()
    )
    return alice_home


class TestUses:
    def test_each_use_has_its_blocks_and_a_valid_pdf(self, full_home: Home) -> None:
        for usage in Usage.values:
            logbook = build(full_home, usage, personal=True, year=2026)
            assert {s.block for s in logbook.sections} <= set(BLOCKS[usage])
            data = pdf.render(logbook)
            assert data.startswith(b"%PDF-")
            assert data.rstrip().endswith(b"%%EOF")

    def test_a_sale_tells_the_home_its_diagnostics_works_equipment_history(
        self, full_home: Home
    ) -> None:
        logbook = build(full_home)
        assert [s.block for s in logbook.sections] == [
            "description",
            "diagnostics",
            "works",
            "equipment",
            "history",
            "papers",
        ]
        text = words(logbook)
        assert "Service the boiler" in text
        assert "New roof" in text
        assert "Sep 1, 2035" in text
        assert "carnet d'information du logement" in text

    def test_an_empty_block_does_not_appear(self, alice_home: Home) -> None:
        logbook = build(alice_home)
        assert logbook.sections == []
        assert "Equipment" not in words(logbook)
        assert pdf.render(logbook).startswith(b"%PDF-")

    def test_the_year_in_review_holds_that_year_only(
        self, alice: User, full_home: Home, owner_room: Room
    ) -> None:
        task = task_services.create_task(
            alice, full_home, title="Old gutters", room=owner_room, due_on=D(2024, 4, 1)
        )
        occurrence = task_services.open_occurrence_of(task)
        assert occurrence is not None
        task_services.complete(alice, occurrence, on=D(2024, 4, 2))
        text = words(build(full_home, Usage.YEAR, year=2026))
        assert "Year in review 2026" in text
        assert "Service the boiler" in text
        assert "Old gutters" not in text
        assert "New roof" not in text  # received in 2025
        assert "Old gutters" in words(build(full_home, Usage.YEAR, year=2024))

    def test_the_emergency_sheet_says_where_to_cut(self, full_home: Home) -> None:
        logbook = build(full_home, Usage.EMERGENCY)
        assert logbook.sections[0].block == "emergency"
        assert "Under the stairs" in words(logbook)

    def test_a_claim_starts_with_its_deadline(self, full_home: Home, owner_room: Room) -> None:
        for damage, days in (
            (Damage.WATER, "5 working days"),
            (Damage.THEFT, "2 working days"),
            (Damage.DISASTER, "30 days"),
        ):
            logbook = build(full_home, Usage.CLAIM, room=owner_room, damage=damage)
            assert logbook.sections[0].block == "claim"
            assert days in " ".join(logbook.sections[0].paragraphs)
        text = words(build(full_home, Usage.CLAIM, room=owner_room))
        assert "Living room" in text
        assert "Boiler" in text
        assert "Service the boiler" in text

    def test_a_claim_on_an_empty_room_holds_no_upkeep_of_another_room(
        self, alice: User, full_home: Home
    ) -> None:
        attic = room_services.create_room(alice, full_home, name="Attic")
        logbook = build(full_home, Usage.CLAIM, room=attic)
        assert "history" not in [s.block for s in logbook.sections]
        assert "Service the boiler" not in words(logbook)

    def test_a_claim_on_a_room_holds_the_upkeep_of_the_room_itself(
        self, alice: User, full_home: Home, owner_room: Room
    ) -> None:
        task = task_services.create_task(
            alice, full_home, title="Paint the ceiling", room=owner_room, due_on=D(2026, 2, 1)
        )
        occurrence = task_services.open_occurrence_of(task)
        assert occurrence is not None
        task_services.complete(alice, occurrence, on=D(2026, 2, 3))
        elsewhere = room_services.create_room(alice, full_home, name="Cellar")
        other = task_services.create_task(
            alice, full_home, title="Sweep the cellar", room=elsewhere, due_on=D(2026, 2, 1)
        )
        occurrence = task_services.open_occurrence_of(other)
        assert occurrence is not None
        task_services.complete(alice, occurrence, on=D(2026, 2, 3))
        text = words(build(full_home, Usage.CLAIM, room=owner_room))
        assert "Paint the ceiling" in text
        assert "Service the boiler" in text
        assert "Sweep the cellar" not in text

    def test_a_claim_on_an_item_holds_that_item_only(
        self, alice: User, full_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        room_services.create_item(alice, owner_room, name="Fridge")
        text = words(build(full_home, Usage.CLAIM, item=owner_item, personal=True))
        assert "Boiler" in text
        assert "Fridge" not in text
        assert "Invoice Dupont 2024" in text

    def test_a_tenant_gets_the_manuals_and_no_history(
        self, alice: User, full_home: Home, owner_item: Item
    ) -> None:
        task_services.add_attachment(
            alice,
            None,
            item=owner_item,
            upload=SimpleUploadedFile("m.pdf", PDF_FILE, "application/pdf"),
            name="Manual",
            kind="manual",
        )
        logbook = build(full_home, Usage.RENTAL)
        papers = next(s for s in logbook.sections if s.block == "papers")
        assert [row[0] for row in papers.rows] == ["Manual"]
        assert "history" not in {s.block for s in logbook.sections}


class TestPersonalData:
    PERSONAL = (
        "Dupont Plumbing",
        "+33 1 23 45 67 89",
        "SN-998877",
        "1,250.00",
        "95.00",
        "Alarm code 4321",
        "Invoice Dupont 2024",
        "Front",
    )

    def test_left_out_by_default_in_every_use(self, full_home: Home, owner_room: Room) -> None:
        for usage in Usage.values:
            logbook = build(full_home, usage, year=2026, room=owner_room)
            text = words(logbook)
            for value in (*self.PERSONAL, full_home.name):
                assert value not in text, (usage, value)
            assert all(not s.photos for s in logbook.sections)
            assert "left out" in text

    def test_given_when_asked(self, full_home: Home) -> None:
        insurance = build(full_home, Usage.INSURANCE, personal=True)
        text = words(insurance)
        assert full_home.name in text
        assert "SN-998877" in text
        assert "1,250.00" in text
        assert "Invoice Dupont 2024" in text
        assert any(s.photos for s in insurance.sections)
        assert "Dupont Plumbing" in words(build(full_home, Usage.EMERGENCY, personal=True))
        assert "Alarm code 4321" in words(build(full_home, Usage.EMERGENCY, personal=True))
        sale = words(build(full_home, personal=True))
        assert "Dupont Plumbing" in sale
        assert "95.00" in sale

    def test_the_box_is_not_ticked_on_the_form(self, alice: User, alice_home: Home) -> None:
        page = logged(alice).get(url(alice_home, usage="sale")).content.decode()
        box = re.search(r'<input type="checkbox" name="personal"[^>]*>', page)
        assert box is not None
        assert "checked" not in box.group(0)


class TestRolesAndIsolation:
    @pytest.mark.parametrize("role", [Role.OWNER, Role.MEMBER, Role.READ_ONLY])
    def test_every_member_makes_one(
        self,
        role: str,
        make_user: Callable[..., User],
        alice_home: Home,
        add_member: Callable[..., object],
    ) -> None:
        user = make_user(f"{role}@example.com")
        add_member(alice_home, user, role)
        client = logged(user)
        assert client.get(url(alice_home)).status_code == 200
        response = make(client, alice_home)
        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"
        assert response["Cache-Control"] == "private, no-store"
        assert 'filename="housecairn-sale.pdf"' in response["Content-Disposition"]
        assert response.content.startswith(b"%PDF-")

    def test_a_stranger_gets_a_404(self, bob: User, alice_home: Home) -> None:
        client = logged(bob)
        assert client.get(url(alice_home)).status_code == 404
        assert make(client, alice_home).status_code == 404

    def test_signed_out_goes_to_sign_in(self, alice_home: Home) -> None:
        response = Client().post(url(alice_home), {"usage": "sale"})
        assert response.status_code == 302
        assert "login" in response["Location"]

    def test_a_room_or_item_of_another_home_is_a_404(
        self, alice: User, bob: User, alice_home: Home, bob_home: Home
    ) -> None:
        room = room_services.create_room(bob, bob_home, name="Bob's cellar")
        item = room_services.create_item(bob, room, name="Bob's safe")
        client = logged(alice)
        assert client.get(url(alice_home, usage="claim", room=str(room.id))).status_code == 404
        assert client.get(url(alice_home, usage="claim", item=str(item.id))).status_code == 404
        assert make(client, alice_home, usage="claim", item=str(item.id)).status_code == 404
        assert client.get(url(alice_home, usage="claim", room="not-a-uuid")).status_code == 404

    def test_another_home_never_comes_in(self, bob: User, bob_home: Home, full_home: Home) -> None:
        room = room_services.create_room(bob, bob_home, name="Bob's cellar")
        room_services.create_item(bob, room, name="Bob's safe", serial_number="BOB-1")
        task_services.create_contractor(bob, bob_home, name="Bob's mason")
        for usage in Usage.values:
            text = words(build(full_home, usage, personal=True, year=2026))
            assert "Bob" not in text, usage

    def test_an_archived_home_still_makes_one(self, alice: User, alice_home: Home) -> None:
        home_services.archive_home(alice, alice_home)
        assert make(logged(alice), alice_home).status_code == 200

    def test_the_example_home_has_none(self, alice: User) -> None:
        example = make_example(alice)
        client = logged(alice)
        assert client.get(url(example)).status_code == 404
        assert make(client, example).status_code == 404
        assert (
            "Logbook (PDF)"
            not in client.get(
                reverse("homes:detail", kwargs={"home_id": example.id})
            ).content.decode()
        )

    def test_making_one_is_in_the_activity_log(self, alice: User, alice_home: Home) -> None:
        make(logged(alice), alice_home, usage="insurance", personal="on")
        event = AuditEvent.objects.get(action="home.logbook", home_id=alice_home.id)
        assert event.detail == {"kind": "insurance", "setting": "personal"}


class TestApi:
    def api(self, home: Home) -> str:
        return reverse("api-v1:home-logbook", kwargs={"home_id": home.id})

    def test_every_member_gets_the_same_pdf(
        self, reader: User, alice_home: Home, api_client: Any
    ) -> None:
        api_client.force_authenticate(reader)
        response = api_client.post(self.api(alice_home), {"usage": "emergency"}, format="json")
        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"
        assert response.content.startswith(b"%PDF-")
        event = AuditEvent.objects.get(action="home.logbook")
        assert event.detail == {"kind": "emergency", "setting": "masked"}

    def test_a_stranger_and_another_home_get_a_404(
        self, alice: User, bob: User, alice_home: Home, bob_home: Home, api_client: Any
    ) -> None:
        api_client.force_authenticate(bob)
        assert api_client.post(self.api(alice_home), {"usage": "sale"}).status_code == 404
        room = room_services.create_room(bob, bob_home, name="Cellar")
        api_client.force_authenticate(alice)
        answer = api_client.post(
            self.api(alice_home), {"usage": "claim", "room": str(room.id)}, format="json"
        )
        assert answer.status_code == 404

    def test_a_bad_request_is_refused(self, alice: User, alice_home: Home, api_client: Any) -> None:
        api_client.force_authenticate(alice)
        for body in ({"usage": "poster"}, {"usage": "year"}, {"usage": "year", "year": 3000}):
            assert api_client.post(self.api(alice_home), body, format="json").status_code == 400


class TestEntries:
    def test_the_page_of_the_home_leads_to_it(self, alice: User, alice_home: Home) -> None:
        page = logged(alice).get(reverse("homes:detail", kwargs={"home_id": alice_home.id}))
        assert url(alice_home) in page.content.decode()

    def test_a_room_and_an_item_prepare_a_claim(
        self, reader: User, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        client = logged(reader)
        room_page = client.get(
            reverse("rooms:detail", kwargs={"home_id": alice_home.id, "room_id": owner_room.id})
        ).content.decode()
        assert f"usage=claim&amp;room={owner_room.id}" in room_page
        item_page = client.get(
            reverse(
                "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
            )
        ).content.decode()
        assert f"usage=claim&amp;item={owner_item.id}" in item_page
        form = client.get(url(alice_home, usage="claim", item=str(owner_item.id)))
        assert form.status_code == 200
        assert "Boiler" in form.content.decode()

    def test_the_back_links_follow_the_return_rule(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        client = logged(alice)
        item_page = reverse(
            "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
        )
        # From an item, the claim form leads back to the item, and names it.
        claim = re.search(r'href="([^"]*usage=claim[^"]*)"', client.get(item_page).content.decode())
        assert claim is not None
        address = claim.group(1).replace("&amp;", "&")
        back = re.search(
            r'class="back-link" href="([^"]*)"[^>]*>.*?</svg>([^<]*)</a>',
            client.get(address).content.decode(),
            re.S,
        )
        assert back is not None
        assert back.group(1) == item_page
        assert owner_item.name in back.group(2)
        # Without `next`, a form leads to the list of the uses, and the list to the home.
        form = client.get(url(alice_home, usage="sale")).content.decode()
        back = re.search(r'class="back-link" href="([^"]*)"[^>]*>.*?</svg>([^<]*)</a>', form, re.S)
        assert back is not None
        assert back.group(1) == url(alice_home)
        assert "Logbook (PDF)" in back.group(2)
        listing = client.get(url(alice_home)).content.decode()
        home_page = reverse("homes:detail", kwargs={"home_id": alice_home.id})
        assert f'class="back-link" href="{home_page}"' in listing

    def test_the_page_lists_the_uses(self, alice: User, alice_home: Home) -> None:
        page = logged(alice).get(url(alice_home)).content.decode()
        for usage in Usage:
            assert f"?usage={usage.value}" in page
        assert 'name="personal"' not in page

    def test_an_unknown_use_shows_the_list_and_a_bad_post_is_refused(
        self, alice: User, alice_home: Home
    ) -> None:
        client = logged(alice)
        assert "?usage=sale" in client.get(url(alice_home, usage="poster")).content.decode()
        assert make(client, alice_home, usage="poster").status_code == 400
        assert make(client, alice_home, usage="year", year="1200").status_code == 422

    def test_a_year_in_review_from_the_form(self, alice: User, alice_home: Home) -> None:
        response = make(logged(alice), alice_home, usage="year", year=str(TODAY.year))
        assert response.status_code == 200
        assert response.content.startswith(b"%PDF-")


class TestSafety:
    def test_markup_typed_in_a_field_is_printed_as_typed(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        room_services.create_item(alice, owner_room, name=HOSTILE[:120], brand="<b>Acme")
        logbook = build(alice_home)
        text = words(logbook)
        assert '<img src="/etc/passwd"/>' in text
        assert "<b>Acme" in text
        data = pdf.render(logbook)
        for mark in (b"/URI", b"/JavaScript", b"/Launch", b"/AcroForm", b"/XObject"):
            assert mark not in data, mark

    def test_control_characters_and_long_text_are_cut(self) -> None:
        assert content.clean("a\x00b\u202ec\n\td") == "abc d"
        long = content.clean("x" * 500)
        assert len(long) == content.MAX_TEXT
        assert long.endswith("…")

    def test_the_font_draws_french(self) -> None:
        assert pdf.markup("Équipement, chaudière, œuvre, 12 €, « oui »") == (
            "Équipement, chaudière, œuvre, 12 €, « oui »"
        )
        assert pdf.markup("A ✓ B") == "A ? B"
        assert pdf.markup("1\u202f890,00\u00a0€") == "1\u00a0890,00\u00a0€"

    def test_the_font_is_embedded(self, full_home: Home) -> None:
        with translation.override("fr"):
            data = pdf.render(build(full_home, Usage.SALE))
        # The text is set in the embedded subset; nothing is drawn in a font of the reader.
        assert data.count(b"/FontFile2") == 2

    def test_a_photo_that_does_not_open_is_left_out(self) -> None:
        assert pdf._image(b"not an image") is None


class TestLimits:
    def test_a_block_lists_its_most_recent_rows_and_counts_the_rest(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        Item.objects.bulk_create(
            Item(home=alice_home, room=owner_room, name=f"Item {n:03}")
            for n in range(content.MAX_ROWS + 30)
        )
        logbook = build(alice_home)
        equipment = next(s for s in logbook.sections if s.block == "equipment")
        assert len(equipment.rows) == content.MAX_ROWS
        assert equipment.more == 30
        assert "And 30 more, not listed." in words(logbook)

    def test_a_big_home_is_made_in_time_and_in_size(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        items = Item.objects.bulk_create(
            Item(home=alice_home, room=owner_room, name=f"Item {n:03} " + "w" * 100)
            for n in range(400)
        )
        tasks = Task.objects.bulk_create(
            Task(home=alice_home, room=owner_room, item=items[n % 400], title=f"Task {n}")
            for n in range(400)
        )
        Occurrence.objects.bulk_create(
            Occurrence(
                home=alice_home,
                task=tasks[n % 400],
                status="done",
                completed_on=D(2025, 1, 1) + datetime.timedelta(days=n % 365),
            )
            for n in range(2000)
        )
        started = time.monotonic()
        data = pdf.render(build(alice_home, personal=True))
        elapsed = time.monotonic() - started
        assert elapsed < 20, elapsed
        assert len(data) < 2 * 1024 * 1024

    def test_photos_are_bounded(
        self, alice: User, alice_home: Home, owner_item: Item, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(content, "MAX_PHOTOS", 3)
        for _n in range(5):
            room_services.add_photo(alice, item=owner_item, upload=upload(image_bytes()))
        photos = next(
            s
            for s in build(alice_home, Usage.INSURANCE, personal=True).sections
            if s.block == "photos"
        )
        assert len(photos.photos) == 3
        assert photos.more == 2

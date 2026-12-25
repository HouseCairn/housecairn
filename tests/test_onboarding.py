"""The first use of a home in three steps, and where people land (docs/adr/0103).

Step 1 makes the home, step 2 its rooms, step 3 its equipment with dated tasks; then Today. Each
step is a plain form: it may be skipped, sent twice or opened again without making anything
twice, and only those who may write in the home reach it.
"""

import datetime
from collections.abc import Callable

import pytest
from django.http import HttpRequest
from django.test import Client, RequestFactory
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes import onboarding
from housecairn.homes import services as home_services
from housecairn.homes.models import Home, Membership, Role
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item, Room, RoomKind
from housecairn.tasks import services as task_services
from housecairn.tasks import task_templates
from housecairn.tasks.models import Occurrence, Task

pytestmark = pytest.mark.django_db

AddMember = Callable[[Home, User, Role], Membership]
HOME_ID = "6f1c2d3e-4b5a-4c6d-8e7f-001122334455"


def client_of(user: User, language: str = "en") -> Client:
    client = Client(HTTP_ACCEPT_LANGUAGE=language)
    client.force_login(user)
    return client


def start(client: Client, name: str = "Cottage", home_id: str = HOME_ID) -> object:
    return client.post(
        reverse("homes:start"),
        {"name": name, "currency": "EUR", "hemisphere": "north", "home_id": home_id},
    )


def rooms_url(home: Home) -> str:
    return reverse("homes:start-rooms", kwargs={"home_id": home.id})


def equipment_url(home: Home) -> str:
    return reverse("homes:start-equipment", kwargs={"home_id": home.id})


def request_with(header: str) -> HttpRequest:
    return RequestFactory().get("/", HTTP_ACCEPT_LANGUAGE=header)


class TestDefaults:
    @pytest.mark.parametrize(
        ("header", "currency", "hemisphere"),
        [
            ("en-US,en;q=0.9", "USD", "north"),
            ("en-AU", "AUD", "south"),
            ("fr-CA,fr;q=0.8", "CAD", "north"),
            ("fr-FR", "EUR", "north"),
            ("pt-BR", "BRL", "south"),
            ("fr", "EUR", "north"),
            ("", "EUR", "north"),
            ("en-ZZ,en-NZ", "NZD", "south"),
        ],
    )
    def test_currency_and_hemisphere_come_from_the_region(
        self, header: str, currency: str, hemisphere: str
    ) -> None:
        """Without the deduction, every home would start in euros and in the north."""
        assert onboarding.defaults_for(request_with(header)) == {
            "currency": currency,
            "hemisphere": hemisphere,
        }

    def test_the_first_step_shows_them_and_lets_them_be_changed(self, alice: User) -> None:
        page = client_of(alice, "en-AU").get(reverse("homes:start")).content.decode()
        assert 'value="AUD"' in page
        assert 'value="south" selected' in page or 'value="south" checked' in page
        assert 'name="home_id"' in page


class TestStepOne:
    def test_it_makes_the_home_and_opens_the_rooms(self, alice: User) -> None:
        response = start(client_of(alice))
        home = Home.objects.get(name="Cottage")
        assert response.status_code == 302
        assert response["Location"] == rooms_url(home)
        assert str(home.id) == HOME_ID
        assert home_services.role_of(alice, home) == Role.OWNER

    def test_sent_twice_it_makes_one_home(self, alice: User) -> None:
        """A double click, or the browser sending the page again, must not make a second home."""
        client = client_of(alice)
        first, second = start(client), start(client)
        assert Home.objects.filter(name="Cottage").count() == 1
        assert first["Location"] == second["Location"]

    def test_the_identifier_of_another_home_makes_a_new_one(
        self, alice: User, bob_home: Home
    ) -> None:
        """A forged identifier opens nothing of someone else, and changes nothing there."""
        response = start(client_of(alice), name="Mine", home_id=str(bob_home.id))
        mine = Home.objects.get(name="Mine")
        assert mine.id != bob_home.id
        assert response["Location"] == rooms_url(mine)
        bob_home.refresh_from_db()
        assert bob_home.name == "Flat"
        assert home_services.role_of(alice, bob_home) is None

    def test_the_old_address_of_a_new_home_leads_to_the_first_step(self, alice: User) -> None:
        client = client_of(alice)
        response = client.get(reverse("homes:create"))
        assert response.status_code == 302
        assert response["Location"] == reverse("homes:start")
        # The guide keeps its form, which makes the example home.
        assert client.get(reverse("homes:create") + "?guide=1").status_code == 200

    def test_signed_out_it_asks_to_sign_in(self) -> None:
        response = Client().get(reverse("homes:start"))
        assert response.status_code == 302
        assert reverse("account_login") in response["Location"]


class TestStepTwo:
    def test_the_rooms_are_made_in_one_send(self, alice: User, alice_home: Home) -> None:
        response = client_of(alice).post(
            rooms_url(alice_home), {"kinds": ["kitchen", "bathroom", "garage"], "bedrooms": "2"}
        )
        assert response.status_code == 302
        assert response["Location"] == equipment_url(alice_home)
        rooms = list(Room.objects.filter(home=alice_home))
        assert sorted(r.kind for r in rooms) == [
            "bathroom",
            "bedroom",
            "bedroom",
            "garage",
            "kitchen",
        ]
        assert sorted(r.name for r in rooms if r.kind == RoomKind.BEDROOM) == [
            "Bedroom 1",
            "Bedroom 2",
        ]

    def test_sent_again_it_adds_nothing_twice(self, alice: User, alice_home: Home) -> None:
        client = client_of(alice)
        data = {"kinds": ["kitchen", "living"], "bedrooms": "1"}
        client.post(rooms_url(alice_home), data)
        client.post(rooms_url(alice_home), data)
        assert Room.objects.filter(home=alice_home).count() == 3
        # Sent later with more, it adds only what is missing, and removes nothing.
        client.post(rooms_url(alice_home), {"kinds": ["kitchen", "attic"], "bedrooms": "2"})
        kinds = sorted(Room.objects.filter(home=alice_home).values_list("kind", flat=True))
        assert kinds == ["attic", "bedroom", "bedroom", "kitchen", "living"]

    def test_opened_again_it_shows_the_rooms_the_home_has(
        self, alice: User, alice_home: Home
    ) -> None:
        room_services.create_room(alice, alice_home, kind=RoomKind.GARAGE)
        page = client_of(alice).get(rooms_url(alice_home)).content.decode()
        assert 'value="garage" id="id_kinds_6" checked' in page
        assert 'value="kitchen" id="id_kinds_0" checked' not in page

    def test_a_home_with_no_room_gets_a_suggestion(self, alice: User, alice_home: Home) -> None:
        page = client_of(alice).get(rooms_url(alice_home)).content.decode()
        assert 'value="kitchen" id="id_kinds_0" checked' in page

    def test_skipped_it_makes_nothing(self, alice: User, alice_home: Home) -> None:
        response = client_of(alice).post(
            rooms_url(alice_home), {"kinds": ["kitchen"], "bedrooms": "3", "skip": "1"}
        )
        assert response["Location"] == equipment_url(alice_home)
        assert not Room.objects.filter(home=alice_home).exists()

    def test_too_many_bedrooms_is_refused(self, alice: User, alice_home: Home) -> None:
        response = client_of(alice).post(rooms_url(alice_home), {"bedrooms": "50"})
        assert response.status_code == 200
        assert not Room.objects.filter(home=alice_home).exists()


@pytest.fixture
def furnished(alice: User, alice_home: Home) -> Home:
    onboarding.add_rooms(alice, alice_home, ["kitchen", "hallway", "utility", "outdoor"], 1)
    return alice_home


class TestStepThree:
    def test_each_equipment_makes_its_item_in_its_room_and_its_tasks(
        self, alice: User, furnished: Home
    ) -> None:
        response = client_of(alice).post(
            equipment_url(furnished), {"equipment": ["smoke-alarm", "gutters"]}
        )
        assert response.status_code == 302
        assert response["Location"] == reverse("tasks:today", kwargs={"home_id": furnished.id})
        alarm = Item.objects.get(home=furnished, name="Smoke alarms")
        assert alarm.room.kind == RoomKind.HALLWAY
        gutters = Item.objects.get(home=furnished, name="Gutters")
        assert gutters.room.kind == RoomKind.OUTDOOR
        library = task_templates.library()
        for item, equipment in ((alarm, "smoke-alarm"), (gutters, "gutters")):
            titles = sorted(t.title.en for t in library.of_equipment(equipment))
            tasks = Task.objects.filter(home=furnished, item=item)
            assert sorted(tasks.values_list("title", flat=True)) == titles
            assert all(task.room_id == item.room_id for task in tasks)

    def test_the_first_dates_are_spread_and_none_is_overdue(
        self, alice: User, furnished: Home
    ) -> None:
        """Without dates, Today stays empty; all on one day, the plan is a wall of tasks."""
        everything = [e.id for e in task_templates.library().equipment]
        client_of(alice).post(equipment_url(furnished), {"equipment": everything})
        today = task_services.today()
        last = today + datetime.timedelta(days=onboarding.SPREAD_DAYS)
        first = Occurrence.objects.filter(home=furnished).select_related("task")
        dated = [o for o in first if o.due_on is not None]
        assert dated
        assert all(o.due_on > today for o in dated)
        unseasonal = [o.due_on for o in dated if o.task.season_start_month is None]
        assert all(day <= last for day in unseasonal)
        assert len(set(unseasonal)) > len(unseasonal) // 2
        # A seasonal task starts in its season.
        for occurrence in dated:
            task = occurrence.task
            if task.season_start_month is not None:
                start, end = task.season_start_month, task.season_end_month
                month = occurrence.due_on.month
                assert (start <= month <= end) if start <= end else (month >= start or month <= end)

    def test_what_comes_back_every_few_years_waits_without_a_date(
        self, alice: User, furnished: Home
    ) -> None:
        """A smoke alarm is replaced ten years after it was made: the plan cannot know when."""
        client_of(alice).post(equipment_url(furnished), {"equipment": ["smoke-alarm"]})
        replace = Occurrence.objects.get(home=furnished, task__title="Replace the smoke alarms")
        test = Occurrence.objects.get(home=furnished, task__title="Test the smoke alarms")
        assert replace.due_on is None
        assert test.due_on is not None

    def test_today_opens_filled_with_a_sentence_on_the_plan(
        self, alice: User, furnished: Home
    ) -> None:
        client = client_of(alice)
        response = client.post(
            equipment_url(furnished), {"equipment": ["smoke-alarm"]}, follow=True
        )
        page = response.content.decode()
        assert "Your plan is ready: 3 tasks. First, on " in page
        assert ": Test the smoke alarms." in page
        assert "Test the smoke alarms" in page.split("Your plan is ready", 1)[1]
        assert "Nothing to do for now." not in page

    def test_sent_twice_it_makes_nothing_twice(self, alice: User, furnished: Home) -> None:
        client = client_of(alice)
        client.post(equipment_url(furnished), {"equipment": ["smoke-alarm", "boiler"]})
        tasks = Task.objects.filter(home=furnished).count()
        items = Item.objects.filter(home=furnished).count()
        client.post(equipment_url(furnished), {"equipment": ["smoke-alarm", "boiler"]})
        assert Task.objects.filter(home=furnished).count() == tasks
        assert Item.objects.filter(home=furnished).count() == items
        page = client.get(equipment_url(furnished)).content.decode()
        assert page.count("Added") == 2

    def test_sent_again_in_another_language_it_makes_nothing_twice(
        self, alice: User, furnished: Home
    ) -> None:
        """What a French page made is found when the same page is sent in English."""
        client_of(alice, "fr").post(equipment_url(furnished), {"equipment": ["smoke-alarm"]})
        tasks = Task.objects.filter(home=furnished).count()
        items = Item.objects.filter(home=furnished).count()
        assert tasks
        assert onboarding.is_added(furnished, "smoke-alarm")
        client_of(alice, "en").post(equipment_url(furnished), {"equipment": ["smoke-alarm"]})
        assert Task.objects.filter(home=furnished).count() == tasks
        assert Item.objects.filter(home=furnished).count() == items

    def test_the_tiles_are_the_common_equipment_and_the_rest_is_in_the_library(
        self, alice: User, furnished: Home
    ) -> None:
        library = task_templates.library()
        page = client_of(alice).get(equipment_url(furnished)).content.decode()
        assert page.count('name="equipment"') == len(library.starting)
        assert 'value="smoke-alarm"' in page
        assert 'value="pool"' not in page
        assert len(library.starting) < len(library.equipment)

    def test_in_french_the_item_and_tasks_are_in_french(self, alice: User, furnished: Home) -> None:
        client_of(alice, "fr").post(equipment_url(furnished), {"equipment": ["smoke-alarm"]})
        assert Item.objects.filter(home=furnished, name="Détecteurs de fumée").exists()
        assert Task.objects.filter(home=furnished, title="Tester les détecteurs de fumée").exists()

    def test_without_rooms_the_tasks_are_made_without_an_item(
        self, alice: User, alice_home: Home
    ) -> None:
        client_of(alice).post(equipment_url(alice_home), {"equipment": ["boiler"]})
        assert not Item.objects.filter(home=alice_home).exists()
        assert Task.objects.filter(home=alice_home, room=None).exists()

    def test_skipped_it_makes_nothing_and_opens_today(self, alice: User, furnished: Home) -> None:
        response = client_of(alice).post(
            equipment_url(furnished), {"equipment": ["boiler"], "skip": "1"}, follow=True
        )
        assert not Task.objects.filter(home=furnished).exists()
        assert "Main house is ready." in response.content.decode()

    def test_an_unknown_equipment_is_refused(self, alice: User, alice_home: Home) -> None:
        with pytest.raises(ValueError, match="no-such"):
            onboarding.add_equipment(alice, alice_home, ["no-such"])
        response = client_of(alice).post(equipment_url(alice_home), {"equipment": ["no-such"]})
        assert response.status_code == 200
        assert not Task.objects.filter(home=alice_home).exists()


class TestTheStepsWorkWithoutScript:
    @pytest.mark.parametrize("step", ["name", "rooms", "equipment"])
    def test_each_step_is_a_plain_form(self, step: str, alice: User, alice_home: Home) -> None:
        url = {
            "name": reverse("homes:start"),
            "rooms": rooms_url(alice_home),
            "equipment": equipment_url(alice_home),
        }[step]
        page = client_of(alice).get(url).content.decode()
        form = page.split('<form method="post" class="card onboarding">', 1)[1].split("</form>")[0]
        assert "hx-" not in form
        assert 'type="submit"' in form


class TestBackLinks:
    def test_each_step_names_where_its_back_link_leads(self, alice: User, alice_home: Home) -> None:
        client = client_of(alice)
        today = reverse("tasks:today", kwargs={"home_id": alice_home.id})
        cases = [
            (reverse("homes:start"), reverse("homes:list"), "My homes"),
            (rooms_url(alice_home), today, "Today"),
            (equipment_url(alice_home), rooms_url(alice_home), "Rooms"),
        ]
        for page, target, label in cases:
            html = client.get(page).content.decode()
            back = html.split('class="back-link', 1)[1].split("</a>", 1)[0]
            assert f'href="{target}"' in back, page
            assert label in back, page


class TestRoles:
    @pytest.mark.parametrize("role", [Role.OWNER, Role.MEMBER])
    def test_who_writes_in_the_home_goes_through_the_steps(
        self, role: Role, alice_home: Home, make_user: Callable[..., User], add_member: AddMember
    ) -> None:
        person = make_user()
        add_member(alice_home, person, role)
        client = client_of(person)
        assert client.get(rooms_url(alice_home)).status_code == 200
        assert client.get(equipment_url(alice_home)).status_code == 200
        client.post(rooms_url(alice_home), {"kinds": ["kitchen"], "bedrooms": "0"})
        assert Room.objects.filter(home=alice_home, kind="kitchen").exists()

    def test_view_only_is_refused(
        self, alice_home: Home, make_user: Callable[..., User], add_member: AddMember
    ) -> None:
        viewer = make_user()
        add_member(alice_home, viewer, Role.READ_ONLY)
        client = client_of(viewer)
        assert client.get(rooms_url(alice_home)).status_code == 403
        assert client.get(equipment_url(alice_home)).status_code == 403
        post = client.post(rooms_url(alice_home), {"kinds": ["kitchen"]})
        assert post.status_code == 403
        post = client.post(equipment_url(alice_home), {"equipment": ["boiler"]})
        assert post.status_code == 403
        assert not Room.objects.filter(home=alice_home).exists()
        assert not Task.objects.filter(home=alice_home).exists()

    def test_another_home_is_not_found(self, bob: User, alice_home: Home, bob_home: Home) -> None:
        """Isolation: the steps of a home of someone else answer 404 and change nothing."""
        client = client_of(bob)
        assert client.get(rooms_url(alice_home)).status_code == 404
        assert client.post(rooms_url(alice_home), {"kinds": ["kitchen"]}).status_code == 404
        response = client.post(equipment_url(alice_home), {"equipment": ["boiler"]})
        assert response.status_code == 404
        assert not Room.objects.filter(home=alice_home).exists()
        assert not Task.objects.filter(home=alice_home).exists()
        # Bob's own home is untouched by Alice's steps, and the other way round.
        onboarding.add_rooms(bob, bob_home, ["kitchen"], 0)
        assert not Room.objects.filter(home=alice_home).exists()

    def test_an_archived_home_takes_no_step(self, alice: User, alice_home: Home) -> None:
        home_services.archive_home(alice, alice_home)
        response = client_of(alice).post(rooms_url(alice_home), {"kinds": ["kitchen"]})
        assert response.status_code == 403
        assert not Room.objects.filter(home=alice_home).exists()

    def test_the_example_home_has_no_step(self, alice: User) -> None:
        from housecairn.guide import services as guide_services

        example = guide_services.create_example_home(alice)
        assert client_of(alice).get(rooms_url(example)).status_code == 404


class TestLandings:
    def test_who_joins_lands_on_today(
        self, alice: User, alice_home: Home, make_user: Callable[..., User]
    ) -> None:
        sent: list[str] = []
        home_services.invite(
            alice,
            alice_home,
            email="carol@example.com",
            role=Role.MEMBER,
            delivery=home_services.Delivery(send=lambda _invitation, raw: sent.append(raw)),
        )
        carol = make_user("carol@example.com")
        response = client_of(carol).post(reverse("invitation", kwargs={"token": sent[0]}))
        assert response.status_code == 302
        assert response["Location"] == reverse("tasks:today", kwargs={"home_id": alice_home.id})
        page = client_of(carol).get(response["Location"]).content.decode()
        assert "Today" in page

    def test_today_says_what_waits_without_a_date(self, alice: User, alice_home: Home) -> None:
        for title in ("Clean the hood", "Bleed the radiators"):
            task_services.create_task(alice, alice_home, title=title)
        page = client_of(alice).get(reverse("tasks:today", kwargs={"home_id": alice_home.id}))
        html = page.content.decode()
        assert "Nothing planned soon: 2 tasks have no date." in html
        assert reverse("tasks:list", kwargs={"home_id": alice_home.id}) in html
        assert "Nothing to do for now." not in html

    def test_today_of_an_empty_home_offers_to_set_it_up(
        self, alice: User, alice_home: Home, make_user: Callable[..., User], add_member: AddMember
    ) -> None:
        url = reverse("tasks:today", kwargs={"home_id": alice_home.id})
        assert rooms_url(alice_home) in client_of(alice).get(url).content.decode()
        viewer = make_user()
        add_member(alice_home, viewer, Role.READ_ONLY)
        assert rooms_url(alice_home) not in client_of(viewer).get(url).content.decode()
        room_services.create_room(alice, alice_home, kind=RoomKind.KITCHEN)
        assert rooms_url(alice_home) not in client_of(alice).get(url).content.decode()

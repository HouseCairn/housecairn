"""To do and Home as the validated layout shows them: the state of the home, what is to buy,
the second column, the tiles of the rooms and the counts of the column (docs/screens/today.md)."""

import datetime
import pathlib
import re
from collections.abc import Callable
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

import housecairn
from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Room
from housecairn.stock import services as stock_services
from housecairn.stock.models import Article
from housecairn.tasks import agenda, materials
from housecairn.tasks import services as task_services
from tests.tasks_fixtures import TODAY

pytest_plugins = ("tests.tasks_fixtures", "tests.rooms_fixtures")
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("frozen_today")]

DAY = datetime.timedelta(days=1)
FR = {"Accept-Language": "fr"}


def today_page(client: Client, home: Home, **extra: str) -> str:
    return client.get(reverse("tasks:today", kwargs={"home_id": home.id}), **extra).text


def text_of(html: str, css_class: str) -> str:
    found = re.search(rf'class="{css_class}"[^>]*>(.*?)</', html, re.S)
    assert found, css_class
    return " ".join(re.sub(r"<[^>]+>", "", found[1]).split())


class TestSummary:
    def test_it_counts_what_is_late_and_what_falls_in_the_week(
        self, alice: User, alice_home: Home
    ) -> None:
        make = task_services.create_task
        make(alice, alice_home, title="Late", due_on=TODAY - 2 * DAY)
        make(alice, alice_home, title="Today", due_on=TODAY)
        make(alice, alice_home, title="Day seven", due_on=TODAY + 7 * DAY)
        make(alice, alice_home, title="Day eight", due_on=TODAY + 8 * DAY)
        summary = agenda.today_summary(alice_home, day=TODAY)
        assert (summary.late, summary.week, summary.open) == (1, 2, 4)
        assert summary.share_on_time == pytest.approx(0.75)

    def test_a_home_with_nothing_open_is_on_time(self, alice_home: Home) -> None:
        summary = agenda.today_summary(alice_home, day=TODAY)
        assert (summary.late, summary.week, summary.share_on_time) == (0, 0, 1.0)

    def test_the_banner_says_it_in_words(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        make = task_services.create_task
        make(alice, alice_home, title="Late", due_on=TODAY - DAY)
        make(alice, alice_home, title="Soon", due_on=TODAY + 2 * DAY)
        html = today_page(signed_in, alice_home)
        assert text_of(html, "summary-title") == "1 thing overdue"
        assert text_of(html, "summary-sub") == "1 to do this week"
        assert 'stroke-dasharray="50 100"' in html
        french = today_page(signed_in, alice_home, headers=FR)
        assert text_of(french, "summary-title") == "1 chose en retard"
        assert text_of(french, "summary-sub") == "1 à faire cette semaine"

    def test_nothing_late_says_everything_is_up_to_date(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task_services.create_task(alice, alice_home, title="Soon", due_on=TODAY + DAY)
        assert text_of(today_page(signed_in, alice_home), "summary-title") == (
            "Everything is up to date"
        )


class TestRows:
    def test_done_is_a_round_check_and_a_repeated_task_says_how_often(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task_services.create_task(
            alice,
            alice_home,
            title="Test the alarms",
            due_on=TODAY,
            repeat_mode="fixed",
            repeat_unit="month",
            repeat_interval=6,
        )
        task_services.create_task(alice, alice_home, title="Once", due_on=TODAY + 3 * DAY)
        html = today_page(signed_in, alice_home)
        assert "every 6 months" in html
        assert html.count("every ") == 1
        assert 'class="check check-urgent"' in html
        assert 'class="check"' in html  # the one due in three days is not urgent yet
        assert '<span class="visually-hidden">Done Test the alarms</span>' in html
        assert "button-done" not in html
        assert "Add a task" not in html  # the "+" adds, not a button of the page

    def test_the_other_views_and_the_report_stay_after_the_lists(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task_services.create_task(alice, alice_home, title="A task", due_on=TODAY)
        html = today_page(signed_in, alice_home)
        views = html.index('class="today-views"')
        assert html.index("A task") < views
        assert html.index('aria-label="To do"', views) > views
        assert html.index("Report a problem", views) > views


class TestToBuyNotice:
    def article(self, alice: User, home: Home, name: str, threshold: str = "5") -> Article:
        return stock_services.create_article(
            alice, home, name=name, unit="piece", threshold=Decimal(threshold)
        )

    def test_nothing_to_buy_shows_no_line(self, signed_in: Client, alice_home: Home) -> None:
        assert 'class="notice"' not in today_page(signed_in, alice_home)

    def test_a_low_item_without_a_task_is_counted(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        self.article(alice, alice_home, "Bulb")
        html = today_page(signed_in, alice_home)
        assert text_of(html, "notice-text") == "1 item to buy"
        assert reverse("stock:list", kwargs={"home_id": alice_home.id}) in html

    def test_it_names_the_task_that_lacks_something(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        filter_ = self.article(alice, alice_home, "Filter", "0")
        self.article(alice, alice_home, "Bulb")
        soon = task_services.create_task(
            alice, alice_home, title="Change the filter", due_on=TODAY + DAY
        )
        materials.add_material(alice, soon, filter_, Decimal("1"))
        html = today_page(signed_in, alice_home)
        assert text_of(html, "notice-text") == (
            "2 items to buy, one of them for “Change the filter”"
        )
        french = today_page(signed_in, alice_home, headers=FR)
        assert text_of(french, "notice-text") == (
            "2 articles à racheter, dont un pour « Change the filter »"
        )


class TestColumn:
    def test_the_counts_of_to_do_and_stock_are_in_the_column(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task_services.create_task(alice, alice_home, title="Late", due_on=TODAY - DAY)
        task_services.create_task(alice, alice_home, title="Later", due_on=TODAY + DAY)
        html = today_page(signed_in, alice_home)
        assert 'aria-label="To do, 1 overdue"' in html
        assert html.count('class="nav-count"') == 1

    def test_no_count_at_zero(self, signed_in: Client, alice_home: Home) -> None:
        assert "nav-count" not in today_page(signed_in, alice_home)

    def test_the_tagline_is_under_the_logo(self, signed_in: Client, alice_home: Home) -> None:
        assert "The upkeep logbook for your home" in today_page(signed_in, alice_home)
        assert "Le carnet d'entretien de la maison" in today_page(signed_in, alice_home, headers=FR)


class TestSecondColumn:
    def test_projects_going_on_and_the_first_rooms(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        from housecairn.projects import services as project_services

        room_services.create_room(alice, alice_home, name="Cellar door", kind="cellar")
        project_services.create_project(
            alice, alice_home, title="Repaint the hall", status="planned"
        )
        project_services.create_project(alice, alice_home, title="Just an idea", status="idea")
        html = today_page(signed_in, alice_home)
        side = html[html.index('class="split-side split-side-desktop"') :]
        assert "Repaint the hall" in side
        assert "Just an idea" not in side
        assert "Cellar door" in side
        assert "Nothing planned" in side

    def test_a_home_with_neither_has_no_column(self, signed_in: Client, alice_home: Home) -> None:
        assert 'class="split-side split-side-desktop"' not in today_page(signed_in, alice_home)


class TestHome:
    def test_each_room_is_a_tile_with_an_icon_a_state_and_its_next_task(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        kitchen = room_services.create_room(alice, alice_home, name="Kitchen", kind="kitchen")
        room_services.create_room(alice, alice_home, name="Spare", kind="other")
        task_services.create_task(
            alice, alice_home, title="Descale", room=kitchen, due_on=TODAY - 2 * DAY
        )
        html = signed_in.get(reverse("rooms:list", kwargs={"home_id": alice_home.id})).text
        assert html.count('class="tile tile-') == 2
        assert 'class="tile tile-late"' in html
        assert 'class="tile tile-ok"' in html
        assert "1 overdue" in html
        assert "Nothing planned" in html
        assert re.search(r"Next: Descale, ", html)
        assert "2 rooms · 1 overdue" in " ".join(re.sub(r"<[^>]+>", "", html).split())

    def test_the_views_of_the_home_are_chips_and_the_old_list_of_links_is_gone(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(reverse("rooms:list", kwargs={"home_id": alice_home.id})).text
        assert "tabs-chips" in html
        assert "Also in this home" not in html
        assert reverse("budget:overview", kwargs={"home_id": alice_home.id}) in html
        assert reverse("projects:list", kwargs={"home_id": alice_home.id}) in html

    def test_every_kind_of_room_has_an_icon(self) -> None:
        from django.template.loader import render_to_string

        from housecairn.rooms.models import RoomKind

        for kind in RoomKind.values:
            drawn = render_to_string("components/icon.html", {"name": f"room-{kind}"})
            assert "<path" in drawn or "<rect" in drawn, kind


class TestRoomPage:
    def page(self, client: Client, room: Room, **extra: str) -> str:
        url = reverse("rooms:detail", kwargs={"home_id": room.home_id, "room_id": room.id})
        return client.get(url, **extra).text

    def test_the_title_has_the_icon_and_the_tasks_come_first_as_rows_with_done(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        room = room_services.create_room(alice, alice_home, name="Kitchen", kind="kitchen")
        task_services.create_task(
            alice,
            alice_home,
            title="Descale",
            room=room,
            due_on=TODAY,
            repeat_mode="fixed",
            repeat_unit="month",
            repeat_interval=3,
        )
        html = self.page(signed_in, room)
        assert re.search(r'class="page-title">\s*<span class="tile-icon"><svg', html)
        assert 'class="check check-urgent"' in html
        assert "every 3 months" in html
        assert html.index("To do here") < html.index('class="split-side"')

    def test_a_project_of_the_room_is_a_band_with_its_amount(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        from housecairn.projects import services as project_services

        room = room_services.create_room(alice, alice_home, name="Hall", kind="hallway")
        project_services.create_project(
            alice,
            alice_home,
            title="Repaint the hall",
            status="planned",
            rooms=[room],
            budget=Decimal("890"),
        )
        html = self.page(signed_in, room)
        assert 'class="band"' in html
        assert "Part of the project: Repaint the hall" in html
        assert "890" in html[html.index('class="band"') :][:600]
        assert "Fait partie du projet : Repaint the hall" in self.page(signed_in, room, headers=FR)

    def test_a_reader_with_no_task_still_sees_the_project_band(
        self, client: Client, alice: User, alice_home: Home, reader: User
    ) -> None:
        from housecairn.projects import services as project_services

        room = room_services.create_room(alice, alice_home, name="Hall", kind="hallway")
        project_services.create_project(
            alice, alice_home, title="Repaint the hall", status="planned", rooms=[room]
        )
        client.force_login(reader)
        assert 'class="band"' in self.page(client, room)


class TestStockAndWelcome:
    def test_stock_says_what_it_is_and_puts_to_buy_beside_all_the_stock(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        stock_services.create_article(
            alice, alice_home, name="Bulb", unit="piece", threshold=Decimal("5")
        )
        html = signed_in.get(reverse("stock:list", kwargs={"home_id": alice_home.id})).text
        assert "What the home keeps for its upkeep" in html
        assert html.index('class="split-main"') < html.index('class="split-side"')
        assert re.search(r"get \d", html)
        assert 'class="pill pill-danger">1</span>' in html

    def test_a_filter_leaves_the_list_alone_in_one_column(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        stock_services.create_article(alice, alice_home, name="Bulb", unit="piece")
        url = reverse("stock:list", kwargs={"home_id": alice_home.id})
        html = signed_in.get(url, {"q": "bul"}).text
        assert 'class="split-main"' not in html
        assert "Bulb" in html

    def test_a_person_without_a_home_sees_the_promise_and_two_ways_in(
        self, client: Client, make_user: Callable[..., User]
    ) -> None:
        client.force_login(make_user("alone@example.com"))
        html = client.get(reverse("index")).text
        assert "Your home's upkeep, remembered for you." in html
        assert html.count("<li>") >= 3
        assert reverse("homes:create") in html
        assert reverse("guide:index") in html
        assert reverse("homes:list") in html
        french = client.get(reverse("index"), headers=FR).text
        assert "Ajouter un logement" in french
        assert "Voir une maison d&#x27;exemple" in french or "Voir une maison d'exemple" in french


class TestCorrectionsOfTheReview:
    """What the review of the layout asked for (PR of the refonte): one button on a room, what is
    to buy for it with Bought, the views of Home on Projects and Costs, the width of the tiles, the
    weeks of To do, the whole-width Done of a task, the groups of More, the welcome on its own."""

    def article(self, alice: User, home: Home, name: str, room: Room | None = None) -> Article:
        article = stock_services.create_article(
            alice, home, name=name, unit="piece", threshold=Decimal("5")
        )
        if room is not None:
            article.rooms.add(room)
        return article

    def test_a_room_has_one_button_and_nothing_empty_but_a_fold(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        room = room_services.create_room(alice, alice_home, name="Kitchen", kind="kitchen")
        url = reverse("rooms:detail", kwargs={"home_id": alice_home.id, "room_id": room.id})
        html = signed_in.get(url).text
        assert html.count('class="button button-secondary button-block"') == 1
        assert "Add a task here" in html
        assert "No photo yet." not in html
        assert "No item in this room yet." not in html
        fold = html[html.index('class="more-actions"') :]
        for label in ("Add common tasks", "Add an item", "Add a photo", "Edit the room"):
            assert label in fold

    def test_to_buy_for_the_room_says_bought_and_comes_back_to_the_room(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        room = room_services.create_room(alice, alice_home, name="Kitchen", kind="kitchen")
        other = room_services.create_room(alice, alice_home, name="Hall", kind="hallway")
        bulb = self.article(alice, alice_home, "Bulb", room)
        self.article(alice, alice_home, "Doormat", other)
        url = reverse("rooms:detail", kwargs={"home_id": alice_home.id, "room_id": room.id})
        html = signed_in.get(url).text
        assert "To buy for this room" in html
        side = html[html.index('class="split-side"') :]
        assert "Bulb" in side
        assert "Doormat" not in side
        assert 'name="quantity" value="6"' in side  # "6", not "6.00"
        assert f'name="return" value="{url}"' in side
        bought = signed_in.post(
            reverse("stock:bought", kwargs={"home_id": alice_home.id, "article_id": bulb.id}),
            {"quantity": "6", "seen": "0", "return": url},
        )
        assert bought.status_code == 302
        assert bought["Location"] == url
        # A "return" that leaves the application is not followed.
        elsewhere = signed_in.post(
            reverse("stock:bought", kwargs={"home_id": alice_home.id, "article_id": bulb.id}),
            {"quantity": "1", "seen": "6", "return": "https://example.com/"},
        )
        assert "example.com" not in elsewhere["Location"]

    def test_a_line_to_buy_in_stock_has_its_room_and_a_whole_quantity(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        room = room_services.create_room(alice, alice_home, name="Cellar", kind="cellar")
        self.article(alice, alice_home, "Salt", room)
        html = signed_in.get(reverse("stock:list", kwargs={"home_id": alice_home.id})).text
        assert re.search(r"Cellar · [^<]*in stock", html)
        assert re.search(r'name="quantity" value="\d+"', html)

    def test_the_tiles_of_home_take_the_width_of_a_computer(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        room_services.create_room(alice, alice_home, name="Hall", kind="hallway")
        html = signed_in.get(reverse("rooms:list", kwargs={"home_id": alice_home.id})).text
        assert 'id="results" class="home-tiles"' in html
        assert f"<h1>{alice_home.name}</h1>" in html

    def test_projects_and_costs_open_with_the_views_of_home(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        kwargs = {"home_id": alice_home.id}
        for view, label in (("projects:list", "Projects"), ("budget:overview", "Costs")):
            html = signed_in.get(reverse(view, kwargs=kwargs)).text
            row = html[html.index('class="tabs tabs-fit tabs-chips"') :].split("</nav>", 1)[0]
            assert (
                f'<a class="tab" href="{reverse(view, kwargs=kwargs)}" aria-current="page">' in row
            )
            assert row.count("aria-current") == 1
            assert label in row

    def test_to_do_reads_overdue_this_week_later(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        make = task_services.create_task
        make(alice, alice_home, title="Clean the gutters", due_on=TODAY + 30 * DAY)
        make(alice, alice_home, title="Swap the vent grille", due_on=TODAY + 2 * DAY)
        make(alice, alice_home, title="Test the alarm", due_on=TODAY - 3 * DAY)
        html = today_page(signed_in, alice_home)
        order = [
            html.index(word)
            for word in ("Test the alarm", "Swap the vent grille", "Clean the gutters")
        ]
        assert order == sorted(order)
        assert "This week" in html
        assert "Later" in html
        # A late row is white and says it with its red pill: no pink ground behind the pill.
        css = (pathlib.Path(housecairn.__file__).parent / "static/css/tasks.css").read_text()
        assert ".task-row-overdue {" not in css
        assert "pill-danger" in html

    def test_the_project_of_the_second_column_has_its_room_and_its_progress(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        from housecairn.projects import services as project_services

        room = room_services.create_room(alice, alice_home, name="Living room", kind="living")
        project = project_services.create_project(
            alice, alice_home, title="Repaint", status="in_progress", rooms=[room]
        )
        first = task_services.create_task(alice, alice_home, title="Choose paint", room=room)
        second = task_services.create_task(alice, alice_home, title="Sand walls", room=room)
        project_services.attach_task(alice, project, first)
        project_services.attach_task(alice, project, second)
        opened = task_services.open_occurrence_of(first)
        assert opened is not None
        task_services.complete(alice, opened)
        html = today_page(signed_in, alice_home)
        side = html[html.index('class="split-side split-side-desktop"') :]
        assert "Living room · 1/2" in side
        assert '<progress max="2" value="1"' in side

    def test_the_notice_is_a_link_not_a_status(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        self.article(alice, alice_home, "Bulb")
        html = today_page(signed_in, alice_home)
        assert '<a class="notice" href=' in html
        assert 'role="status" href' not in html

    def test_a_task_opens_on_done_then_moves_and_folds_the_rest(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        room = room_services.create_room(alice, alice_home, name="Bathroom", kind="bathroom")
        article = self.article(alice, alice_home, "Filter")
        task = task_services.create_task(
            alice, alice_home, title="Change the filter", room=room, due_on=TODAY + DAY
        )
        materials.add_material(alice, task, article, Decimal("1"))
        url = reverse("tasks:detail", kwargs={"home_id": alice_home.id, "task_id": task.id})
        html = signed_in.get(url).text
        assert 'class="split-side"' in html
        assert html.index('class="crumbs"') < html.index("<h1>")
        assert html.index("Done") < html.index("Postpone") < html.index("More actions")
        assert "Edit the task" in html[html.index("More actions") :]
        assert "1 \u00d7 Filter" in html
        assert "Not enough in stock" in html
        assert f'name="return" value="{url}"' in html  # Bought, where it is read
        assert "Change what you need" in html

    def test_more_has_three_groups(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(reverse("more")).text
        titles = re.findall(r"<h2>(.*?)</h2>", html)
        assert titles == ["The home", "Me", "Help"]
        assert "Advanced settings" in html
        assert "Sign out" in html

    def test_the_welcome_of_a_person_without_a_home_takes_the_whole_screen(
        self, client: Client, make_user: Callable[..., User]
    ) -> None:
        client.force_login(make_user("alone@example.com"))
        html = client.get(reverse("index")).text
        assert "welcome-full" in html
        assert reverse("more") in html
        assert reverse("homes:list") in html

    def test_a_phone_names_the_home_in_the_bar_when_there_is_one(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(reverse("tasks:today", kwargs={"home_id": alice_home.id})).text
        assert f'<span class="brand-name">{alice_home.name}</span>' in html

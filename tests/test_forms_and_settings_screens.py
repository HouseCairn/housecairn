"""The forms, the confirmations, the calendar, the settings and the account pages as the mock-up
draws them (design guide, Forms): an icon on the title, the main fields and a fold for the rest,
one danger button on a confirmation, a deletion offered as a plain line, rows in place of tables,
no dashed frame."""

import datetime
import re
from pathlib import Path
from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.notifications.models import Device, Preference
from housecairn.notifications.services import add_channel
from housecairn.projects.models import Project
from housecairn.rooms.models import Item, Room
from housecairn.stock.models import Article
from housecairn.tasks import services
from housecairn.tasks.models import Contractor, Occurrence, Task

pytest_plugins = (
    "tests.tasks_fixtures",
    "tests.rooms_fixtures",
    "tests.stock_fixtures",
    "tests.projects_fixtures",
)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]

TITLE_WITH_ICON = r'<div class="page-title"><span class="tile-icon">.*?<h1>'
CSS = Path(__file__).resolve().parents[1] / "src" / "housecairn" / "static" / "css"


def main_of(html: str) -> str:
    return html.split('<main id="main"', 1)[1]


def get(client: Client, name: str, **kwargs: object) -> str:
    response = client.get(reverse(name, kwargs=kwargs))
    assert response.status_code == 200
    return main_of(response.content.decode())


@pytest.fixture
def contractor(alice: User, alice_home: Home) -> Contractor:
    return services.create_contractor(alice, alice_home, name="Pipes Ltd", phone="0102030405")


class TestFoldedFields:
    """`{% form_fields %}`: the main fields in the card, the others in one fold."""

    def test_a_new_contractor_form_folds_the_details(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "tasks:contractor-create", home_id=alice_home.id)
        fold = html.split('<details class="form-section"', 1)[1].split("</details>", 1)[0]
        assert "More details" in fold
        for name in ("phone", "email", "address", "note"):
            assert f'name="{name}"' in fold
        assert 'name="name"' not in fold
        assert 'name="name"' in html.split('<details class="form-section"', 1)[0]
        assert "open" not in html.split('<details class="form-section"', 1)[1].split(">", 1)[0]

    def test_the_fold_is_open_when_the_contractor_has_a_value(
        self, signed_in: Client, alice_home: Home, contractor: Contractor
    ) -> None:
        html = get(
            signed_in, "tasks:contractor-edit", home_id=alice_home.id, contractor_id=contractor.id
        )
        opening = html.split('<details class="form-section"', 1)[1].split(">", 1)[0]
        assert "open" in opening
        assert "0102030405" in html

    def test_the_fold_is_open_when_a_folded_field_is_refused(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        response = signed_in.post(
            reverse("tasks:contractor-create", kwargs={"home_id": alice_home.id}),
            {"name": "Pipes Ltd", "email": "not an address"},
        )
        assert response.status_code == 200
        html = main_of(response.content.decode())
        opening = html.split('<details class="form-section"', 1)[1].split(">", 1)[0]
        assert "open" in opening

    def test_a_stock_item_folds_what_is_rarely_filled_in(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "stock:create", home_id=alice_home.id)
        before, fold = html.split('<details class="form-section"', 1)
        assert 'name="name"' in before
        assert 'name="unit"' in before
        assert 'name="ean"' in before
        assert 'name="compatible_items"' in before
        assert 'name="dimensions"' in fold
        assert 'name="storage_location"' in fold

    def test_the_notification_reminders_fold_the_quiet_hours(self, signed_in: Client) -> None:
        html = get(signed_in, "notifications:index")
        assert 'name="days_before"' in html
        fold = html.split('<details class="form-section"', 1)[1]
        assert 'name="quiet_start"' in fold.split("</details>", 1)[0]

    def test_the_quiet_hours_stay_folded_while_the_preferences_are_the_default(
        self, signed_in: Client
    ) -> None:
        # `overdue_recap` is on by default: a default is not something the person chose.
        html = get(signed_in, "notifications:index")
        assert '<details class="form-section" open' not in html
        assert '<details class="form-section"' in html

    def test_the_quiet_hours_open_once_the_person_has_set_them(
        self, signed_in: Client, alice: User
    ) -> None:
        preference = Preference.objects.get_or_create(user=alice)[0]
        preference.quiet_start = datetime.time(22, 0)
        preference.quiet_end = datetime.time(7, 0)
        preference.save()
        html = get(signed_in, "notifications:index")
        assert '<details class="form-section" open' in html

    def test_a_default_that_was_switched_off_is_a_choice(
        self, signed_in: Client, alice: User
    ) -> None:
        preference = Preference.objects.get_or_create(user=alice)[0]
        preference.overdue_recap = False
        preference.save()
        html = get(signed_in, "notifications:index")
        assert '<details class="form-section" open' in html


class TestTitlesAndDeletions:
    def test_a_form_title_has_its_icon(
        self, signed_in: Client, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        for name, kwargs in (
            ("tasks:create", {"home_id": alice_home.id}),
            ("rooms:create", {"home_id": alice_home.id}),
            ("stock:create", {"home_id": alice_home.id}),
            ("tasks:contractor-create", {"home_id": alice_home.id}),
            ("projects:create", {"home_id": alice_home.id}),
            ("reports:create", {"home_id": alice_home.id}),
            ("homes:details", {"home_id": alice_home.id}),
            ("rooms:memory", {"home_id": alice_home.id, "room_id": owner_room.id}),
            ("api-tokens:new", {}),
        ):
            html = get(signed_in, name, **kwargs)
            assert re.search(
                r'<div class="page-title"><span class="tile-icon">.*?<h1>', html, re.S
            ), name

    def test_a_deletion_under_an_edit_form_is_a_plain_line(
        self, signed_in: Client, alice_home: Home, owner_task: Task, owner_room: Room
    ) -> None:
        for name, kwargs in (
            ("tasks:edit", {"home_id": alice_home.id, "task_id": owner_task.id}),
            ("rooms:edit", {"home_id": alice_home.id, "room_id": owner_room.id}),
        ):
            html = get(signed_in, name, **kwargs)
            assert 'class="danger-link"' in html, name
            assert "button-danger" not in html, name

    def test_a_deletion_that_posts_is_a_plain_line_too(
        self, signed_in: Client, alice: User, settings: Any
    ) -> None:
        # The channel and device pages hold the deletion in a form: `button.danger-link`.
        settings.HOUSECAIRN_NOTIFICATIONS_ENABLED = True
        channel = add_channel(
            alice, name="Phone", url="tgram://123456789:fixture-not-a-token/987654"
        )
        device = Device.objects.create(
            user=alice,
            name="Phone",
            endpoint="sealed",
            endpoint_hash="0" * 64,
            p256dh="sealed",
            auth="sealed",
            service="Google",
        )
        for name, kwargs in (
            ("notifications:channel", {"channel_id": channel.id}),
            ("notifications:device", {"device_id": device.id}),
        ):
            html = get(signed_in, name, **kwargs)
            assert re.search(r'<button[^>]*class="danger-link"', html), name
        assert "button.danger-link" in (CSS / "forms.css").read_text()

    def test_the_icon_of_a_title_keeps_its_size_when_the_title_wraps(self) -> None:
        css = (CSS / "components.css").read_text()
        rule = css.split("\n.tile-icon {", 1)[1].split("}", 1)[0]
        assert "flex: none" in rule

    def test_a_deletion_page_has_the_title_of_a_deletion(
        self, signed_in: Client, alice_home: Home, owner_task: Task
    ) -> None:
        html = get(signed_in, "tasks:delete", home_id=alice_home.id, task_id=owner_task.id)
        assert re.search(r'<span class="tile-icon tile-danger">.*?<h1>', html, re.S)

    def test_the_titles_come_from_the_component(self) -> None:
        """A page title is `components/page_title.html`, not a copy of its markup."""
        templates = CSS.parent.parent / "templates"
        allowed = {
            "components/page_title.html",
            "allauth/elements/h1.html",
            "homes/home_detail.html",  # the title carries the pills of an archived or example home
            "rooms/room_detail.html",  # the title carries the room's own picture and actions
        }
        copies = [
            str(path.relative_to(templates))
            for path in templates.rglob("*.html")
            if 'class="page-title"' in path.read_text()
            and str(path.relative_to(templates)) not in allowed
        ]
        assert copies == []

    def test_the_title_of_a_card_is_restyled_on_the_account_pages_only(self) -> None:
        css = (CSS / "forms.css").read_text()
        assert ".account-page .card > h2:first-child" in css
        assert "\n.card > h2:first-child" not in css


class TestConfirmations:
    def test_a_confirmation_has_one_danger_button_and_a_plain_cancel(
        self, signed_in: Client, alice_home: Home, owner_task: Task, owner_room: Room
    ) -> None:
        for name, kwargs in (
            ("tasks:delete", {"home_id": alice_home.id, "task_id": owner_task.id}),
            ("rooms:delete", {"home_id": alice_home.id, "room_id": owner_room.id}),
        ):
            html = get(signed_in, name, **kwargs)
            assert 'class="card confirm"' in html, name
            assert html.count("button-danger") == 1, name
            assert 'data-discard class="button button-secondary"' in html, name
            assert "tile-icon tile-danger" in html, name

    def test_the_other_confirmations_take_the_same_look(
        self,
        signed_in: Client,
        alice_home: Home,
        contractor: Contractor,
        article: Article,
        living_room_project: Project,
    ) -> None:
        for name, kwargs in (
            (
                "tasks:contractor-delete",
                {"home_id": alice_home.id, "contractor_id": contractor.id},
            ),
            ("stock:delete", {"home_id": alice_home.id, "article_id": article.id}),
            ("projects:delete", {"home_id": alice_home.id, "project_id": living_room_project.id}),
        ):
            html = get(signed_in, name, **kwargs)
            assert "card confirm" in html, name
            assert "tile-danger" in html, name


class TestCalendar:
    def test_the_bar_moves_through_time_with_round_buttons(self, signed_in: Client) -> None:
        html = get(signed_in, "calendar:week")
        nav = html.split('<nav class="calendar-nav"', 1)[1].split("</nav>", 1)[0]
        for move in ("prev", "next", "today"):
            assert f'data-calendar="{move}"' in nav
        assert nav.count("calendar-step") >= 2
        assert "pill pill-sand" in nav

    def test_the_filters_are_folded_until_one_is_applied(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "calendar:week")
        opening = html.split('<details class="fold calendar-filters"', 1)[1].split(">", 1)[0]
        assert "open" not in opening
        filtered = signed_in.get(reverse("calendar:week"), {"priority": "high"})
        opening = filtered.content.decode().split('<details class="fold calendar-filters"', 1)[1]
        assert "open" in opening.split(">", 1)[0]

    def test_a_task_of_the_week_has_the_round_done_button(
        self, signed_in: Client, owner_task: Task
    ) -> None:
        response = signed_in.get(reverse("calendar:week"), {"date": "2026-06-13"})
        html = main_of(response.content.decode())
        assert 'class="check"' in html
        assert ">Done<" not in html.split('class="check"', 1)[1].split("</button>", 1)[0]


class TestListsAreRows:
    def test_the_tokens_are_a_list_not_a_table(self, signed_in: Client, alice_home: Home) -> None:
        signed_in.post(
            reverse("api-tokens:new"),
            {"name": "Home Assistant", "scopes": ["read"], "homes": [alice_home.id]},
        )
        html = get(signed_in, "api-tokens:list")
        assert "<table" not in html
        assert "Home Assistant" in html

    def test_the_sessions_are_rows_with_an_icon(self, signed_in: Client) -> None:
        html = get(signed_in, "usersessions_list")
        assert '<li class="row row-wrap">' in html
        assert 'class="avatar"' in html

    def test_the_household_members_have_an_initial(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = get(signed_in, "homes:household", home_id=alice_home.id)
        assert 'class="avatar"' in html
        assert '<details class="fold"' in html  # Invite someone

    def test_the_history_rows_say_the_outcome_with_an_icon(
        self, signed_in: Client, alice: User, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        services.complete(alice, owner_occurrence)
        done = signed_in.get(
            reverse("tasks:list", kwargs={"home_id": alice_home.id}), {"status": "done"}
        )
        assert "state-icon" in done.content.decode()


class TestAccountPages:
    def test_a_signed_in_account_page_has_a_title_with_its_icon(self, signed_in: Client) -> None:
        html = get(signed_in, "account_change_password")
        assert 'class="page-title"' in html
        assert "tile-icon" in html

    def test_the_sign_in_form_is_a_card_with_its_action_under_the_fields(
        self, client: Client
    ) -> None:
        html = main_of(client.get(reverse("account_login")).content.decode())
        form = html.split('<form method="post"', 1)[1].split("</form>", 1)[0]
        assert 'class="card"' in html.split('<form method="post"', 1)[1].split(">", 1)[0]
        assert 'class="auth-actions form-submit"' in form


class TestNoDashedFrame:
    def test_no_style_sheet_draws_a_dashed_border(self) -> None:
        offenders = [path.name for path in CSS.glob("*.css") if "dashed" in path.read_text()]
        assert offenders == []

    def test_the_offline_page_is_a_message_card(self, client: Client) -> None:
        html = client.get(reverse("offline")).content.decode()
        assert "card hero" in html
        assert "hero-icon" in html

"""What an action says back, and what the keyboard and the screen reader are given.

The banner names the task and the date, Postpone can be taken back, a deletion names what it
deleted, a person who may only look is told so (and not that the page is forbidden), and the
scripts that keep a form from being sent twice and close a panel with Escape are on every page.
"""

import datetime
from collections.abc import Callable

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.tasks import services
from housecairn.tasks.models import Occurrence, Status, Task

pytest_plugins = ("tests.tasks_fixtures", "tests.stock_fixtures")
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]

HTMX = {"HTTP_HX_REQUEST": "true"}


def act(name: str, home: Home, occurrence: Occurrence) -> str:
    return reverse(
        f"tasks:{name}",
        kwargs={"home_id": home.id, "task_id": occurrence.task_id, "occurrence_id": occurrence.id},
    )


class TestBannerNamesTheTask:
    def test_done_and_skipped_say_which_task(
        self, signed_in: Client, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        today = reverse("tasks:today", kwargs={"home_id": alice_home.id})
        response = signed_in.post(
            act("complete", alice_home, owner_occurrence),
            {"next": today, "in_place": "row"},
            **HTMX,
        )
        assert "Done: Change the smoke detector battery" in response.content.decode()
        signed_in.post(act("undo", alice_home, owner_occurrence), {"next": today})
        response = signed_in.post(
            act("skip", alice_home, owner_occurrence), {"next": today, "in_place": "row"}, **HTMX
        )
        assert "Skipped this time: Change the smoke detector battery" in response.content.decode()

    def test_undo_says_what_came_back(
        self, signed_in: Client, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        today = reverse("tasks:today", kwargs={"home_id": alice_home.id})
        signed_in.post(act("complete", alice_home, owner_occurrence), {"next": today})
        response = signed_in.post(
            act("undo", alice_home, owner_occurrence),
            {"next": today, "in_place": "banner"},
            **HTMX,
        )
        assert (
            "Undone: Change the smoke detector battery is back to do." in response.content.decode()
        )

    def test_a_closed_row_has_its_own_undo_for_the_keyboard(
        self, signed_in: Client, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        today = reverse("tasks:today", kwargs={"home_id": alice_home.id})
        row = signed_in.post(
            act("complete", alice_home, owner_occurrence),
            {"next": today, "in_place": "row"},
            **HTMX,
        ).content.decode()
        assert 'class="button-secondary button-small row-undo"' in row
        # The page itself, not an answer to an action, never carries it.
        assert "row-undo" not in signed_in.get(today).content.decode()


class TestPostponeCanBeTakenBack:
    def postpone(
        self, signed_in: Client, home: Home, occurrence: Occurrence, to: datetime.date
    ) -> str:
        response = signed_in.post(act("postpone", home, occurrence), {"due_on": to.isoformat()})
        assert response.status_code == 302
        return signed_in.get(response["Location"]).content.decode()

    def test_the_banner_says_the_date_and_the_task_and_offers_undo(
        self,
        signed_in: Client,
        alice_home: Home,
        owner_occurrence: Occurrence,
        frozen_today: datetime.date,
    ) -> None:
        page = self.postpone(
            signed_in, alice_home, owner_occurrence, frozen_today + datetime.timedelta(days=3)
        )
        assert "Postponed to " in page
        assert "Change the smoke detector battery" in page
        assert "/unpostpone/" in page
        # Read once, like the others: the next page has no banner.
        again = signed_in.get(
            reverse(
                "tasks:detail",
                kwargs={"home_id": alice_home.id, "task_id": owner_occurrence.task_id},
            )
        ).content.decode()
        assert "/unpostpone/" not in again

    def test_undo_puts_the_date_and_the_status_back(
        self,
        signed_in: Client,
        alice_home: Home,
        owner_occurrence: Occurrence,
        frozen_today: datetime.date,
    ) -> None:
        before = owner_occurrence.due_on
        page = self.postpone(
            signed_in, alice_home, owner_occurrence, frozen_today + datetime.timedelta(days=3)
        )
        assert owner_occurrence.pk
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.status == Status.POSTPONED
        marker = 'name="due_on" value="'
        assert marker in page
        response = signed_in.post(
            act("unpostpone", alice_home, owner_occurrence),
            {
                "due_on": before.isoformat() if before else "",
                "status": Status.PLANNED,
                "postponed_from": "",
            },
        )
        assert response.status_code == 302
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.status == Status.PLANNED
        assert owner_occurrence.due_on == before
        assert owner_occurrence.postponed_from is None

    def test_a_closed_occurrence_stays_closed(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        owner_occurrence: Occurrence,
        frozen_today: datetime.date,
    ) -> None:
        services.complete(alice, owner_occurrence)
        owner_occurrence.refresh_from_db()
        signed_in.post(
            act("unpostpone", alice_home, owner_occurrence),
            {"due_on": frozen_today.isoformat(), "status": Status.PLANNED, "postponed_from": ""},
        )
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.status == Status.DONE

    @pytest.mark.parametrize("status", ["done", "skipped", "nonsense"])
    def test_only_open_statuses_come_back(
        self,
        signed_in: Client,
        alice_home: Home,
        owner_occurrence: Occurrence,
        frozen_today: datetime.date,
        status: str,
    ) -> None:
        self.postpone(
            signed_in, alice_home, owner_occurrence, frozen_today + datetime.timedelta(days=3)
        )
        signed_in.post(
            act("unpostpone", alice_home, owner_occurrence),
            {"due_on": frozen_today.isoformat(), "status": status, "postponed_from": ""},
        )
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.status == Status.POSTPONED

    def test_a_wrong_date_is_refused_with_a_message(
        self,
        signed_in: Client,
        alice_home: Home,
        owner_occurrence: Occurrence,
        frozen_today: datetime.date,
    ) -> None:
        self.postpone(
            signed_in, alice_home, owner_occurrence, frozen_today + datetime.timedelta(days=3)
        )
        response = signed_in.post(
            act("unpostpone", alice_home, owner_occurrence),
            {"due_on": "not-a-date", "status": Status.PLANNED, "postponed_from": ""},
            follow=True,
        )
        assert "Enter a valid date." in response.content.decode()
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.status == Status.POSTPONED


class TestDeletionNamesWhatWasDeleted:
    def test_the_message_has_the_title(
        self, signed_in: Client, alice_home: Home, owner_task: Task
    ) -> None:
        response = signed_in.post(
            reverse("tasks:delete", kwargs={"home_id": alice_home.id, "task_id": owner_task.id}),
            follow=True,
        )
        assert "Task deleted: Change the smoke detector battery" in response.content.decode()


class TestViewOnly:
    def test_a_reader_is_told_on_every_page_of_the_home(
        self, client: Client, reader: User, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        client.force_login(reader)
        page = client.get(reverse("tasks:today", kwargs={"home_id": alice_home.id}))
        assert "View only: you can see this home, not change it." in page.content.decode()

    def test_a_member_who_writes_is_not(
        self, client: Client, member: User, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        client.force_login(member)
        page = client.get(reverse("tasks:today", kwargs={"home_id": alice_home.id}))
        assert "View only: you can see this home" not in page.content.decode()

    def test_a_change_refused_to_a_reader_does_not_say_the_page_is_forbidden(
        self, client: Client, reader: User, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        client.force_login(reader)
        response = client.get(reverse("tasks:create", kwargs={"home_id": alice_home.id}))
        assert response.status_code == 403
        body = response.content.decode()
        assert "You can view this home but not change it. Ask a manager of the home." in body
        assert "You do not have permission to see this page." not in body

    def test_a_stranger_keeps_the_plain_refusal(
        self, client: Client, make_user: Callable[..., User], alice_home: Home
    ) -> None:
        client.force_login(make_user("stranger@example.com"))
        response = client.get(reverse("tasks:create", kwargs={"home_id": alice_home.id}))
        assert response.status_code in (403, 404)
        if response.status_code == 403:
            assert "View only" not in response.content.decode()


class TestScriptsOfThePage:
    def test_the_busy_and_escape_scripts_are_on_the_page(
        self, signed_in: Client, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        page = signed_in.get(
            reverse("tasks:today", kwargs={"home_id": alice_home.id})
        ).content.decode()
        assert "js/busy.js" in page
        assert "js/escape-close.js" in page

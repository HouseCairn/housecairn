"""Tasks that come back by use: the readings of their counter (docs/adr/0113)."""

import datetime
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.apitokens import services as token_services
from housecairn.homes import services as home_services
from housecairn.homes.models import Home, Membership, Role
from housecairn.sync.models import Change
from housecairn.tasks import services, usage
from housecairn.tasks.models import USAGE_COUNT_MAX, Occurrence, Status, Task, UsageReading
from tests.data_support import archive_bytes, export_data
from tests.tasks_fixtures import TODAY

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]


def by_use(user: User, home: Home, threshold: str = "500", **extra: Any) -> Task:
    return services.create_task(
        user,
        home,
        title="Clean the heat pump filter",
        usage_threshold=Decimal(threshold),
        usage_unit="hour",
        **extra,
    )


def open_of(task: Task) -> Occurrence:
    found = services.open_occurrence_of(task)
    assert found is not None
    return found


def read(user: User, task: Task, value: str, **extra: Any) -> usage.Recorded:
    return usage.record_reading(user, task, value=Decimal(value), **extra)


def readings_url(home: Home) -> str:
    return reverse("api-v1:home-reading-list", kwargs={"home_id": home.id})


def bearer(api_client: APIClient, user: User, home: Home, *scopes: str) -> APIClient:
    _token, raw = token_services.issue_token(user, name="ha", scopes=list(scopes), homes=[home])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return api_client


class TestCounting:
    def test_the_first_reading_starts_the_count_and_the_next_ones_add_the_rise(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        assert read(alice, task, "1200").reading.counted == 0
        assert read(alice, task, "1300.5").reading.counted == Decimal("100.5")
        current = open_of(task)
        assert current.usage_used == Decimal("100.5")
        assert current.due_on is None

    def test_reaching_the_threshold_makes_the_open_time_due_today(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home, "100")
        read(alice, task, "0")
        read(alice, task, "99")
        assert open_of(task).due_on is None
        read(alice, task, "100")
        current = open_of(task)
        assert current.due_on == TODAY
        assert current.status == Status.PLANNED
        assert services.open_occurrences(alice_home, day=TODAY).filter(pk=current.pk).exists()

    def test_a_counter_reset_counts_its_whole_value(self, alice: User, alice_home: Home) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "480")
        assert read(alice, task, "12").reading.counted == Decimal("12")
        assert read(alice, task, "20").reading.counted == Decimal("8")
        assert open_of(task).usage_used == Decimal("20")

    def test_the_calendar_still_wins_when_it_comes_first(
        self, alice: User, alice_home: Home
    ) -> None:
        """By use and every year: the first of the two (docs/adr/0113)."""
        task = by_use(
            alice,
            alice_home,
            repeat_mode="after_last",
            repeat_unit="year",
            repeat_interval=1,
            due_on=TODAY + datetime.timedelta(days=200),
        )
        read(alice, task, "0")
        read(alice, task, "600")
        assert open_of(task).due_on == TODAY
        closing = services.complete(alice, open_of(task))
        assert closing.next is not None
        assert closing.next.due_on == TODAY.replace(year=TODAY.year + 1)
        assert closing.next.usage_used == 0

    def test_a_task_by_use_only_comes_back_without_a_date(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        closing = services.complete(alice, open_of(task))
        assert closing.next is not None
        assert closing.next.due_on is None
        assert closing.next.status == Status.PLANNED

    def test_a_threshold_lowered_under_the_use_makes_it_due_today(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home, "500")
        read(alice, task, "0")
        read(alice, task, "300")
        services.update_task(alice, task, usage_threshold=Decimal("250"))
        assert open_of(task).due_on == TODAY

    def test_without_a_threshold_the_task_is_no_longer_by_use(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        services.update_task(alice, task, usage_threshold=None)
        task.refresh_from_db()
        assert task.usage_unit == ""
        with pytest.raises(ValidationError):
            read(alice, task, "10")

    def test_a_threshold_needs_its_unit(self, alice: User, alice_home: Home) -> None:
        with pytest.raises(ValidationError) as caught:
            services.create_task(alice, alice_home, title="x", usage_threshold=Decimal("5"))
        assert "usage_unit" in caught.value.message_dict


class TestSentTwice:
    def test_the_same_key_is_kept_once(self, alice: User, alice_home: Home) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "100")
        first = read(alice, task, "150", key="ha-42")
        again = read(alice, task, "150", key="ha-42")
        assert first.created
        assert not again.created
        assert again.reading.pk == first.reading.pk
        assert open_of(task).usage_used == Decimal("50")
        assert UsageReading.objects.filter(task=task).count() == 2

    def test_the_same_key_with_another_value_is_refused(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "100", key="ha-1")
        with pytest.raises(ValidationError) as caught:
            read(alice, task, "101", key="ha-1")
        assert "key" in caught.value.message_dict

    def test_the_same_value_at_the_same_instant_is_the_same_reading(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        at = timezone.now() - datetime.timedelta(minutes=1)
        read(alice, task, "10", taken_at=at - datetime.timedelta(hours=1))
        first = read(alice, task, "40", taken_at=at)
        again = read(alice, task, "40", taken_at=at)
        assert not again.created
        assert again.reading.pk == first.reading.pk
        assert open_of(task).usage_used == Decimal("30")

    def test_the_same_value_later_adds_nothing(self, alice: User, alice_home: Home) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "10")
        read(alice, task, "40")
        assert read(alice, task, "40").reading.counted == 0
        assert open_of(task).usage_used == Decimal("30")

    def test_the_api_answers_200_to_a_retry(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(task.id), "value": "120", "key": "retry-1"}
        first = api_client.post(readings_url(alice_home), body, format="json")
        again = api_client.post(readings_url(alice_home), body, format="json")
        assert (first.status_code, again.status_code) == (201, 200)
        assert first.json()["id"] == again.json()["id"]
        assert again.json()["created"] is False
        assert UsageReading.objects.filter(task=task).count() == 1


class TestHostileValues:
    @pytest.mark.parametrize(
        "value",
        ["-1", "NaN", "Infinity", "-Infinity", "1e30", "10000000000", "1.234", "abc", "", None],
    )
    def test_a_value_out_of_range_is_refused_by_the_api(
        self, api_client: APIClient, alice: User, alice_home: Home, value: Any
    ) -> None:
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(task.id), "value": value}
        response = api_client.post(readings_url(alice_home), body, format="json")
        assert response.status_code == 400
        assert "value" in response.json()
        assert not UsageReading.objects.exists()

    @pytest.mark.parametrize("value", [Decimal("-1"), Decimal("NaN"), Decimal("Infinity")])
    def test_a_value_out_of_range_is_refused_by_the_service(
        self, alice: User, alice_home: Home, value: Decimal
    ) -> None:
        task = by_use(alice, alice_home)
        with pytest.raises(ValidationError):
            usage.record_reading(alice, task, value=value)
        assert not UsageReading.objects.exists()

    def test_a_reading_from_the_future_is_refused(self, alice: User, alice_home: Home) -> None:
        task = by_use(alice, alice_home)
        with pytest.raises(ValidationError) as caught:
            read(alice, task, "1", taken_at=timezone.now() + datetime.timedelta(hours=1))
        assert "taken_at" in caught.value.message_dict

    def test_a_reading_older_than_the_last_is_refused_and_writes_nothing(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "10")
        read(alice, task, "20")
        with pytest.raises(ValidationError) as caught:
            read(alice, task, "30", taken_at=timezone.now() - datetime.timedelta(days=1))
        assert "taken_at" in caught.value.message_dict
        assert open_of(task).usage_used == Decimal("10")
        assert UsageReading.objects.filter(task=task).count() == 2

    def test_a_reading_of_another_century_is_refused(self, alice: User, alice_home: Home) -> None:
        task = by_use(alice, alice_home)
        long_ago = datetime.datetime(1900, 1, 1, tzinfo=datetime.UTC)
        with pytest.raises(ValidationError):
            read(alice, task, "1", taken_at=long_ago)

    def test_a_key_too_long_is_refused_and_control_characters_are_dropped(
        self, alice: User, alice_home: Home, api_client: APIClient
    ) -> None:
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(task.id), "value": "1", "key": "k" * 65}
        assert api_client.post(readings_url(alice_home), body, format="json").status_code == 400
        assert read(alice, task, "2", key=" a\x00b\u202ec ").reading.key == "abc"

    def test_a_key_that_cleans_down_to_nothing_is_refused(
        self, alice: User, alice_home: Home, api_client: APIClient
    ) -> None:
        """Kept without a key, a retry of it would count twice."""
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(task.id), "value": "1", "key": "\x01\u202e\x7f"}
        response = api_client.post(readings_url(alice_home), body, format="json")
        assert response.status_code == 400
        assert "key" in response.json()
        with pytest.raises(ValidationError):
            read(alice, task, "1", key="\x01\u200b")
        assert not UsageReading.objects.exists()

    def test_a_task_that_does_not_count_use_is_refused(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_task: Task
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(owner_task.id), "value": "1"}
        response = api_client.post(readings_url(alice_home), body, format="json")
        assert response.status_code == 400

    def test_a_count_beyond_its_bound_is_refused_not_cut(
        self, alice: User, alice_home: Home
    ) -> None:
        """No silent truncation: the count that would pass its bound is a message."""
        task = by_use(alice, alice_home)
        read(alice, task, "0")
        Occurrence.objects.filter(pk=open_of(task).pk).update(
            usage_used=USAGE_COUNT_MAX - Decimal("5")
        )
        with pytest.raises(ValidationError) as caught:
            read(alice, task, "10")
        assert "mark it done" in " ".join(caught.value.messages)
        assert open_of(task).usage_used == USAGE_COUNT_MAX - Decimal("5")
        task.refresh_from_db()
        assert task.usage_last == 0

    def test_the_kept_readings_are_bounded_and_the_use_stays(
        self, alice: User, alice_home: Home, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(usage, "KEPT_READINGS", 3)
        task = by_use(alice, alice_home, "1000")
        for value in range(0, 60, 10):
            read(alice, task, str(value))
        assert UsageReading.objects.filter(task=task).count() == 3
        assert open_of(task).usage_used == Decimal("50")


class TestClosingAndUndo:
    def test_a_reading_given_with_done_counts_on_it_and_the_next_starts_from_it(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "1000")
        done = open_of(task)
        closing = services.complete(alice, done, reading=Decimal("1400"))
        done.refresh_from_db()
        assert done.usage_used == Decimal("400")
        assert closing.next is not None
        assert closing.next.usage_used == 0
        assert read(alice, task, "1450").reading.counted == Decimal("50")

    def test_the_counter_given_after_done_starts_the_next_time(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "1000")
        done = open_of(task)
        services.complete(alice, done)
        services.update_occurrence(alice, done, reading=Decimal("1300"))
        done.refresh_from_db()
        assert done.usage_used == Decimal("300")
        assert open_of(task).usage_used == 0
        assert read(alice, task, "1310").reading.counted == Decimal("10")

    def test_the_counter_after_done_is_refused_once_readings_came_in(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "1000")
        done = open_of(task)
        services.complete(alice, done)
        read(alice, task, "1010")
        assert not usage.takes_closing_reading(done)
        with pytest.raises(ValidationError):
            services.update_occurrence(alice, done, reading=Decimal("1005"))

    def test_an_undo_brings_the_use_of_the_next_time_back(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "0")
        read(alice, task, "100")
        done = open_of(task)
        services.complete(alice, done)
        read(alice, task, "130")
        reopened = services.undo(alice, done)
        assert reopened.usage_used == Decimal("130")
        assert UsageReading.objects.filter(task=task, occurrence=reopened).count() == 3

    def at_the_bound(self, alice: User, alice_home: Home) -> tuple[Occurrence, Occurrence]:
        """A time done and its next one, each with the most use a time can count."""
        task = by_use(alice, alice_home)
        read(alice, task, "0")
        done = open_of(task)
        services.complete(alice, done)
        following = Occurrence.objects.get(follows=done)
        Occurrence.objects.filter(pk__in=[done.pk, following.pk]).update(usage_used=USAGE_COUNT_MAX)
        done.refresh_from_db()
        return done, following

    def test_an_undo_that_would_pass_the_bound_is_refused_by_the_api(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        """Said, never cut: the sum of the two counts is a 400 with a message, not a 500."""
        done, following = self.at_the_bound(alice, alice_home)
        api_client.force_authenticate(alice)
        url = reverse(
            "api-v1:home-occurrence-undo",
            kwargs={"home_id": alice_home.id, "occurrence_id": done.id},
        )
        response = api_client.post(url)
        assert response.status_code == 400
        assert "can no longer be undone" in response.content.decode()
        assert Occurrence.objects.get(pk=done.pk).status == Status.DONE
        assert Occurrence.objects.get(pk=done.pk).usage_used == USAGE_COUNT_MAX
        assert Occurrence.objects.get(pk=following.pk).usage_used == USAGE_COUNT_MAX
        assert Occurrence.objects.filter(pk=following.pk, deleted_at__isnull=True).exists()

    def test_an_undo_that_would_pass_the_bound_is_refused_on_the_web(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        done, following = self.at_the_bound(alice, alice_home)
        url = reverse(
            "tasks:undo",
            kwargs={"home_id": alice_home.id, "task_id": done.task_id, "occurrence_id": done.id},
        )
        response = signed_in.post(url, follow=True)
        assert "can no longer be undone" in response.content.decode()
        assert Occurrence.objects.get(pk=done.pk).status == Status.DONE
        assert Occurrence.objects.get(pk=following.pk).usage_used == USAGE_COUNT_MAX
        assert Occurrence.objects.filter(pk=following.pk, deleted_at__isnull=True).exists()

    def test_a_phone_closing_a_task_by_use_only_gets_its_next_time(
        self, alice: User, alice_home: Home
    ) -> None:
        """The phone reads it as done once; the repairs of the push make the next time."""
        from housecairn.sync import repairs

        task = by_use(alice, alice_home)
        current = open_of(task)
        Occurrence.objects.filter(pk=current.pk).update(
            status=Status.DONE, status_before=Status.PLANNED, completed_on=TODAY
        )
        session = repairs.Session(home=alice_home, user=alice)
        session.touched = {repairs.OCCURRENCE: {current.pk}}
        session._usage_successors()
        following = Occurrence.objects.get(follows=current)
        assert following.is_open
        assert following.due_on is None


class TestRolesAndIsolation:
    def test_a_read_only_member_cannot_send_a_reading(
        self,
        api_client: APIClient,
        alice: User,
        bob: User,
        alice_home: Home,
        add_member: Callable[[Home, User, Role], Membership],
    ) -> None:
        add_member(alice_home, bob, Role.READ_ONLY)
        task = by_use(alice, alice_home)
        with pytest.raises(PermissionDenied):
            read(bob, task, "1")
        bearer(api_client, bob, alice_home, "events")
        body = {"task": str(task.id), "value": "1"}
        assert api_client.post(readings_url(alice_home), body, format="json").status_code == 403
        assert not UsageReading.objects.exists()

    def test_a_member_can_send_a_reading(
        self,
        alice: User,
        bob: User,
        alice_home: Home,
        add_member: Callable[[Home, User, Role], Membership],
    ) -> None:
        add_member(alice_home, bob, Role.MEMBER)
        task = by_use(alice, alice_home)
        assert read(bob, task, "1").reading.taken_by == bob

    def test_a_task_of_another_home_is_not_found(
        self, api_client: APIClient, alice: User, bob: User, alice_home: Home, bob_home: Home
    ) -> None:
        theirs = by_use(bob, bob_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(theirs.id), "value": "1"}
        assert api_client.post(readings_url(alice_home), body, format="json").status_code == 404
        # And the home of someone else does not exist for this token.
        body = {"task": str(theirs.id), "value": "1"}
        assert api_client.post(readings_url(bob_home), body, format="json").status_code == 404
        assert not UsageReading.objects.exists()

    @pytest.mark.parametrize("scope", ["read", "write"])
    def test_only_a_token_that_may_post_events_sends_readings(
        self, api_client: APIClient, alice: User, alice_home: Home, scope: str
    ) -> None:
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, scope)
        body = {"task": str(task.id), "value": "1"}
        assert api_client.post(readings_url(alice_home), body, format="json").status_code == 403

    def test_an_events_token_reads_nothing_of_the_task(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, "events")
        url = reverse(
            "api-v1:home-task-detail", kwargs={"home_id": alice_home.id, "task_id": task.id}
        )
        assert api_client.get(url).status_code == 403

    def test_the_answer_to_a_reading_holds_nothing_of_the_task(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        """An `events` token writes readings; threshold, unit, use and date stay unread."""
        task = by_use(alice, alice_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"task": str(task.id), "value": "12"}
        response = api_client.post(readings_url(alice_home), body, format="json")
        assert response.status_code == 201
        assert set(response.json()) == {"id", "value", "taken_at", "counted", "created"}

    def test_an_archived_home_takes_no_reading(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        home_services.archive_home(alice, alice_home)
        api_client.force_authenticate(alice)
        body = {"task": str(task.id), "value": "1"}
        assert api_client.post(readings_url(alice_home), body, format="json").status_code == 403


class TestScreens:
    def detail(self, home: Home, task: Task) -> str:
        return reverse("tasks:detail", kwargs={"home_id": home.id, "task_id": task.id})

    def test_the_form_makes_a_task_by_use(self, signed_in: Client, alice_home: Home) -> None:
        url = reverse("tasks:create", kwargs={"home_id": alice_home.id})
        response = signed_in.post(
            url,
            {
                "title": "Descale the coffee machine",
                "priority": "normal",
                "hide_days_before": "0",
                "repeat_unit": "month",
                "by_use": "on",
                "usage_threshold": "200",
                "usage_unit": "cycle",
            },
        )
        assert response.status_code == 302
        task = Task.objects.get(title="Descale the coffee machine")
        assert (task.usage_threshold, task.usage_unit) == (Decimal("200"), "cycle")
        assert task.repeat_mode == "once"
        page = signed_in.get(self.detail(alice_home, task)).content.decode()
        assert "Comes back after 200 cycles." in page
        assert "data-use" in page

    def test_the_form_without_the_box_keeps_no_threshold(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        url = reverse("tasks:create", kwargs={"home_id": alice_home.id})
        signed_in.post(
            url,
            {
                "title": "Water the plants",
                "priority": "normal",
                "hide_days_before": "0",
                "repeat_unit": "month",
                "usage_threshold": "200",
                "usage_unit": "cycle",
            },
        )
        task = Task.objects.get(title="Water the plants")
        assert task.usage_threshold is None
        assert task.usage_unit == ""

    def test_a_task_that_does_not_count_use_shows_no_block(
        self, signed_in: Client, alice_home: Home, owner_task: Task
    ) -> None:
        page = signed_in.get(self.detail(alice_home, owner_task)).content.decode()
        assert "data-use" not in page
        assert (
            reverse(
                "tasks:reading-add", kwargs={"home_id": alice_home.id, "task_id": owner_task.id}
            )
            not in page
        )

    def test_a_reading_is_saved_from_the_page_of_the_task(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "1000")
        url = reverse("tasks:reading-add", kwargs={"home_id": alice_home.id, "task_id": task.id})
        response = signed_in.post(url, {"value": "1250.5"})
        assert response.status_code == 302
        assert open_of(task).usage_used == Decimal("250.5")

    def test_a_hostile_value_on_the_page_writes_nothing(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        url = reverse("tasks:reading-add", kwargs={"home_id": alice_home.id, "task_id": task.id})
        for value in ("-3", "NaN", "1e99", "<script>"):
            signed_in.post(url, {"value": value})
        assert not UsageReading.objects.exists()

    def test_a_read_only_member_cannot_post_a_reading_from_the_page(
        self,
        client: Client,
        alice: User,
        alice_home: Home,
        reader: User,
    ) -> None:
        task = by_use(alice, alice_home)
        client.force_login(reader)
        url = reverse("tasks:reading-add", kwargs={"home_id": alice_home.id, "task_id": task.id})
        assert client.post(url, {"value": "5"}).status_code == 403
        assert not UsageReading.objects.exists()
        page = client.get(self.detail(alice_home, task)).content.decode()
        assert "data-use" in page
        assert url not in page

    def test_the_sheet_of_a_time_done_asks_for_the_counter_of_a_task_by_use_only(
        self, signed_in: Client, alice: User, alice_home: Home, owner_occurrence: Occurrence
    ) -> None:
        task = by_use(alice, alice_home)
        done = open_of(task)
        services.complete(alice, done)
        services.complete(alice, owner_occurrence)

        def sheet(occurrence: Occurrence) -> str:
            url = reverse(
                "tasks:occurrence-edit",
                kwargs={
                    "home_id": alice_home.id,
                    "task_id": occurrence.task_id,
                    "occurrence_id": occurrence.id,
                },
            )
            return signed_in.get(url).content.decode()

        assert 'name="reading"' in sheet(done)
        assert 'name="reading"' not in sheet(owner_occurrence)


class TestDataAndPhones:
    def test_the_threshold_and_the_readings_go_into_the_export(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "10", key="k-1")
        data = export_data(archive_bytes(alice_home))
        row = next(r for r in data["tasks"] if r["id"] == str(task.id))
        assert (row["usage_threshold"], row["usage_unit"]) == ("500.00", "hour")
        assert [r["key"] for r in data["usage_readings"]] == ["k-1"]

    def test_the_server_keeps_the_threshold_and_the_use_to_itself(
        self, alice: User, alice_home: Home
    ) -> None:
        """The protocol of the phone is unchanged (docs/adr/0113)."""
        task = by_use(alice, alice_home)
        before = Change.objects.count()
        read(alice, task, "0")
        read(alice, task, "10")
        assert Change.objects.count() == before
        fields = [
            name for change in Change.objects.filter(row_id=task.pk) for name in change.fields
        ]
        assert not [name for name in fields if name.startswith("usage")]

    def test_the_due_date_set_by_the_use_is_sent_to_the_phones(
        self, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home, "5")
        read(alice, task, "0")
        current = open_of(task)
        before = Change.objects.filter(row_id=current.pk).count()
        read(alice, task, "6")
        changed = Change.objects.filter(row_id=current.pk).order_by("-pk").first()
        assert changed is not None
        assert Change.objects.filter(row_id=current.pk).count() > before
        assert "due_on" in changed.fields
        assert "usage_used" not in changed.fields

    def test_the_api_of_a_task_says_where_its_use_stands(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        task = by_use(alice, alice_home)
        read(alice, task, "100")
        read(alice, task, "130")
        api_client.force_authenticate(alice)
        url = reverse(
            "api-v1:home-task-detail", kwargs={"home_id": alice_home.id, "task_id": task.id}
        )
        body = api_client.get(url).json()
        assert body["usage_threshold"] == "500.00"
        assert body["usage_used"] == "30.00"
        assert body["usage_last"] == "130.00"
        response = api_client.patch(url, {"usage_threshold": "-5"}, format="json")
        assert response.status_code == 400

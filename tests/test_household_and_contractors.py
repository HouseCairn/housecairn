"""Taking a task in charge, the appointment of a contractor, the verdict on a contractor, and
the reminders that follow (docs/adr/0110)."""

import datetime
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.test.utils import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.accounts.names import person_name
from housecairn.homes.models import Home
from housecairn.notifications import reminders
from housecairn.notifications.models import Delivery, Kind, Preference
from housecairn.sync.models import Change
from housecairn.tasks import services, vcard
from housecairn.tasks.models import Contractor, Occurrence, Task
from tests.data_support import archive_bytes, export_data
from tests.tasks_fixtures import TODAY
from tests.test_notifications_reminders import at, outbox, reachable  # noqa: F401

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]


def web(name: str, home: Home, task: Task, occurrence: Occurrence) -> str:
    return reverse(
        f"tasks:{name}",
        kwargs={"home_id": home.id, "task_id": task.id, "occurrence_id": occurrence.id},
    )


def api(name: str, home: Home, occurrence: Occurrence) -> str:
    return reverse(
        f"api-v1:home-occurrence-{name}",
        kwargs={"home_id": home.id, "occurrence_id": occurrence.id},
    )


def detail(home: Home, task: Task) -> str:
    return reverse("tasks:detail", kwargs={"home_id": home.id, "task_id": task.id})


@pytest.fixture
def pipes(alice: User, alice_home: Home) -> Contractor:
    return services.create_contractor(alice, alice_home, name="Pipes Ltd", trade="plumber")


def due_in(days: int) -> datetime.date:
    return TODAY + datetime.timedelta(days=days)


def booked_task(alice: User, home: Home, pipes: Contractor, days: int = 30) -> Occurrence:
    task = services.create_task(
        alice, home, title="Service the boiler", due_on=due_in(days), contractor=pipes
    )
    occurrence = services.open_occurrence_of(task)
    assert occurrence is not None
    return occurrence


class TestTaking:
    def test_a_person_takes_a_task_and_lets_it_go(
        self, alice: User, member: User, owner_occurrence: Occurrence
    ) -> None:
        pk = owner_occurrence.pk

        def holder() -> User | None:
            holder_of: User | None = Occurrence.objects.get(pk=pk).taken_by
            return holder_of

        services.take(alice, owner_occurrence)
        assert holder() == alice
        # Taking it again is the same thing, not an error.
        services.take(alice, owner_occurrence)
        # Another member lets it go, and takes it.
        services.release(member, owner_occurrence)
        assert holder() is None
        services.take(member, owner_occurrence)
        assert holder() == member

    def test_someone_else_who_has_it_blocks_a_second_taking(
        self, alice: User, member: User, owner_occurrence: Occurrence
    ) -> None:
        services.take(alice, owner_occurrence)
        with pytest.raises(ValidationError):
            services.take(member, owner_occurrence)
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.taken_by == alice

    def test_a_reader_cannot_take_nor_release(
        self, alice: User, reader: User, owner_occurrence: Occurrence
    ) -> None:
        with pytest.raises(PermissionDenied):
            services.take(reader, owner_occurrence)
        services.take(alice, owner_occurrence)
        with pytest.raises(PermissionDenied):
            services.release(reader, owner_occurrence)

    def test_a_closed_time_cannot_be_taken(self, alice: User, owner_occurrence: Occurrence) -> None:
        services.complete(alice, owner_occurrence)
        with pytest.raises(ValidationError):
            services.take(alice, owner_occurrence)

    def test_it_is_kept_on_the_server_and_sends_nothing_to_a_phone(
        self, alice: User, owner_occurrence: Occurrence
    ) -> None:
        before = Change.objects.count()
        services.take(alice, owner_occurrence)
        services.release(alice, owner_occurrence)
        assert Change.objects.count() == before

    def test_the_next_time_starts_free(self, alice: User, owner_occurrence: Occurrence) -> None:
        services.take(alice, owner_occurrence)
        closing = services.complete(alice, owner_occurrence)
        assert closing.next is not None
        assert closing.next.taken_by is None

    def test_the_screen_offers_it_to_a_writer_only(
        self,
        client: Client,
        alice: User,
        reader: User,
        alice_home: Home,
        owner_task: Task,
        owner_occurrence: Occurrence,
    ) -> None:
        client.force_login(alice)
        page = client.get(detail(alice_home, owner_task)).content.decode()
        assert "I take care of it" in page
        client.post(web("take", alice_home, owner_task, owner_occurrence))
        page = client.get(detail(alice_home, owner_task)).content.decode()
        assert f"{person_name(alice)} takes care of it." in page
        assert "Let go" in page
        assert "I take care of it" not in page
        client.force_login(reader)
        page = client.get(detail(alice_home, owner_task)).content.decode()
        assert f"{person_name(alice)} takes care of it." in page
        assert "Let go" not in page
        assert "I take care of it" not in page
        refused = client.post(web("release", alice_home, owner_task, owner_occurrence))
        assert refused.status_code == 403
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.taken_by == alice

    def test_the_button_speaks_for_the_holder_only(
        self,
        client: Client,
        alice: User,
        member: User,
        alice_home: Home,
        owner_task: Task,
        owner_occurrence: Occurrence,
    ) -> None:
        # Someone else has it: the button frees the task, it does not say "I let go".
        services.take(member, owner_occurrence)
        client.force_login(alice)
        page = client.get(detail(alice_home, owner_task)).content.decode()
        assert "Free the task" in page
        assert "Let go" not in page
        # Their own task: the button says so.
        client.force_login(member)
        page = client.get(detail(alice_home, owner_task)).content.decode()
        assert "Let go" in page
        assert "Free the task" not in page

    def test_the_row_of_today_names_who_is_on_it(
        self,
        client: Client,
        alice: User,
        alice_home: Home,
        owner_task: Task,
        owner_occurrence: Occurrence,
    ) -> None:
        client.force_login(alice)
        client.post(web("take", alice_home, owner_task, owner_occurrence))
        page = client.get(reverse("tasks:today", kwargs={"home_id": alice_home.id}))
        assert f"{person_name(alice)} is on it" in page.content.decode()

    def test_another_home_is_a_404(
        self,
        client: Client,
        bob: User,
        bob_home: Home,
        alice_home: Home,
        owner_task: Task,
        owner_occurrence: Occurrence,
    ) -> None:
        client.force_login(bob)
        for name in ("take", "release", "appointment"):
            assert (
                client.post(web(name, alice_home, owner_task, owner_occurrence)).status_code == 404
            )
        owner_occurrence.refresh_from_db()
        assert owner_occurrence.taken_by is None

    def test_the_api_takes_releases_and_shows_it(
        self,
        api_client: APIClient,
        alice: User,
        member: User,
        alice_home: Home,
        owner_occurrence: Occurrence,
    ) -> None:
        api_client.force_authenticate(alice)
        shown = api_client.post(api("take", alice_home, owner_occurrence)).json()
        assert shown["taken_by"] == str(alice.id)
        assert shown["taken_by_name"] == person_name(alice)
        api_client.force_authenticate(member)
        assert api_client.post(api("take", alice_home, owner_occurrence)).status_code == 400
        freed = api_client.post(api("release", alice_home, owner_occurrence)).json()
        assert freed["taken_by"] is None
        assert freed["taken_by_name"] == ""

    def test_the_api_refuses_a_reader_and_another_home(
        self,
        api_client: APIClient,
        reader: User,
        bob: User,
        bob_home: Home,
        alice_home: Home,
        owner_occurrence: Occurrence,
    ) -> None:
        api_client.force_authenticate(reader)
        assert api_client.post(api("take", alice_home, owner_occurrence)).status_code == 403
        api_client.force_authenticate(bob)
        for name in ("take", "release", "appointment"):
            assert api_client.post(api(name, alice_home, owner_occurrence)).status_code == 404


class TestAppointment:
    def test_it_is_recorded_changed_and_taken_back(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.set_appointment(alice, occurrence, due_in(10))
        occurrence.refresh_from_db()
        assert occurrence.appointment_on == due_in(10)
        services.set_appointment(alice, occurrence, TODAY)
        services.set_appointment(alice, occurrence, None)
        occurrence.refresh_from_db()
        assert occurrence.appointment_on is None

    def test_it_needs_a_contractor_and_a_date_not_in_the_past(
        self, alice: User, alice_home: Home, pipes: Contractor, owner_occurrence: Occurrence
    ) -> None:
        with pytest.raises(ValidationError) as none:
            services.set_appointment(alice, owner_occurrence, due_in(3))
        assert "appointment_on" in none.value.message_dict
        occurrence = booked_task(alice, alice_home, pipes)
        with pytest.raises(ValidationError) as past:
            services.set_appointment(alice, occurrence, due_in(-1))
        assert "appointment_on" in past.value.message_dict
        with pytest.raises(ValidationError):
            services.set_appointment(alice, occurrence, due_in(365 * 101))

    def test_a_reader_and_a_closed_time_are_refused(
        self, alice: User, reader: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        with pytest.raises(PermissionDenied):
            services.set_appointment(reader, occurrence, due_in(3))
        services.complete(alice, occurrence)
        with pytest.raises(ValidationError):
            services.set_appointment(alice, occurrence, due_in(3))

    def test_it_is_taken_back_when_the_task_loses_its_contractor(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.set_appointment(alice, occurrence, due_in(10))
        services.update_task(alice, occurrence.task, contractor=None)
        occurrence.refresh_from_db()
        assert occurrence.appointment_on is None

    def test_it_is_taken_back_when_the_contractor_is_deleted(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.set_appointment(alice, occurrence, due_in(10))
        services.delete_contractor(alice, pipes)
        occurrence.refresh_from_db()
        assert occurrence.task.contractor_id is None
        assert occurrence.appointment_on is None

    def test_a_task_keeping_its_contractor_keeps_the_appointment(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.set_appointment(alice, occurrence, due_in(10))
        services.update_task(alice, occurrence.task, title="Service the boiler again")
        occurrence.refresh_from_db()
        assert occurrence.appointment_on == due_in(10)

    def test_it_stays_when_the_task_is_postponed(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.set_appointment(alice, occurrence, due_in(10))
        services.postpone(alice, occurrence, due_in(40))
        occurrence.refresh_from_db()
        assert occurrence.appointment_on == due_in(10)

    def test_the_booking_starts_six_weeks_before_the_date(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        far = booked_task(alice, alice_home, pipes, days=43)
        near = booked_task(alice, alice_home, pipes, days=42)
        late = booked_task(alice, alice_home, pipes, days=-5)
        assert not services.needs_booking(far, TODAY)
        assert services.needs_booking(near, TODAY)
        assert services.needs_booking(late, TODAY)
        near = services.set_appointment(alice, near, due_in(40))
        assert not services.needs_booking(near, TODAY)
        plain = services.create_task(alice, alice_home, title="Dust", due_on=due_in(3))
        current = services.open_occurrence_of(plain)
        assert current is not None
        assert not services.needs_booking(current, TODAY)

    def test_the_task_page_nudges_then_shows_the_day(
        self, client: Client, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        client.force_login(alice)
        occurrence = booked_task(alice, alice_home, pipes, days=20)
        task = occurrence.task
        page = client.get(detail(alice_home, task)).content.decode()
        assert "To book with Pipes Ltd" in page
        assert web("appointment", alice_home, task, occurrence) in page
        sent = client.post(
            web("appointment", alice_home, task, occurrence),
            {"appointment_on": due_in(9).isoformat()},
        )
        assert sent.status_code == 302
        page = client.get(detail(alice_home, task)).content.decode()
        assert "To book with" not in page
        assert "Appointment" in page

    def test_the_task_far_from_its_date_shows_nothing_to_book(
        self, client: Client, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        client.force_login(alice)
        occurrence = booked_task(alice, alice_home, pipes, days=200)
        page = client.get(detail(alice_home, occurrence.task)).content.decode()
        assert "To book with" not in page

    def test_the_pill_shows_the_appointment_unless_the_task_is_late(
        self, client: Client, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        client.force_login(alice)
        occurrence = booked_task(alice, alice_home, pipes, days=6)
        services.set_appointment(alice, occurrence, due_in(3))
        today = reverse("tasks:today", kwargs={"home_id": alice_home.id})
        assert "Appointment " in client.get(today).content.decode()
        Occurrence.objects.filter(pk=occurrence.pk).update(due_on=due_in(-3))
        page = client.get(today).content.decode()
        assert "3 days late" in page
        assert "Appointment " not in page

    def test_the_form_refuses_a_bad_date_and_a_reader(
        self, client: Client, alice: User, reader: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        url = web("appointment", alice_home, occurrence.task, occurrence)
        client.force_login(alice)
        assert client.get(url).status_code == 200
        bad = client.post(url, {"appointment_on": due_in(-2).isoformat()})
        assert bad.status_code == 200
        assert "not in the past" in bad.content.decode()
        client.force_login(reader)
        assert client.get(url).status_code == 403
        assert client.post(url, {"appointment_on": due_in(2).isoformat()}).status_code == 403
        occurrence.refresh_from_db()
        assert occurrence.appointment_on is None

    def test_the_api(
        self, api_client: APIClient, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        api_client.force_authenticate(alice)
        url = api("appointment", alice_home, occurrence)
        shown = api_client.post(url, {"appointment_on": due_in(7).isoformat()}, format="json")
        assert shown.json()["appointment_on"] == due_in(7).isoformat()
        assert api_client.post(url, {"appointment_on": "x"}, format="json").status_code == 400
        assert api_client.post(url, {}, format="json").status_code == 400
        past = api_client.post(url, {"appointment_on": due_in(-1).isoformat()}, format="json")
        assert past.status_code == 400
        gone = api_client.post(url, {"appointment_on": None}, format="json")
        assert gone.json()["appointment_on"] is None

    def test_the_api_does_not_write_it_by_patch(
        self, api_client: APIClient, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.complete(alice, occurrence)
        api_client.force_authenticate(alice)
        url = reverse(
            "api-v1:home-occurrence-detail",
            kwargs={"home_id": alice_home.id, "occurrence_id": occurrence.id},
        )
        api_client.patch(url, {"appointment_on": due_in(3).isoformat()}, format="json")
        occurrence.refresh_from_db()
        assert occurrence.appointment_on is None

    def test_it_goes_into_the_export(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        occurrence = booked_task(alice, alice_home, pipes)
        services.take(alice, occurrence)
        services.set_appointment(alice, occurrence, due_in(7))
        rows = export_data(archive_bytes(alice_home))["occurrences"]
        row = next(r for r in rows if r["id"] == str(occurrence.id))
        assert row["appointment_on"] == due_in(7).isoformat()
        assert row["taken_by"] == str(alice.id)


class TestVerdict:
    def test_it_is_kept_and_shown(
        self, client: Client, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        services.update_contractor(alice, pipes, standing="avoid")
        pipes.refresh_from_db()
        assert pipes.standing == "avoid"
        client.force_login(alice)
        for name, args in (
            ("contractor-detail", {"contractor_id": pipes.id}),
            ("contractors", {}),
        ):
            page = client.get(
                reverse(f"tasks:{name}", kwargs={"home_id": alice_home.id, **args})
            ).content.decode()
            assert "Avoid" in page

    def test_it_is_in_the_form_and_the_api(
        self,
        client: Client,
        api_client: APIClient,
        alice: User,
        alice_home: Home,
        pipes: Contractor,
    ) -> None:
        client.force_login(alice)
        edit = reverse(
            "tasks:contractor-edit", kwargs={"home_id": alice_home.id, "contractor_id": pipes.id}
        )
        sent = client.post(edit, {"name": "Pipes Ltd", "trade": "plumber", "standing": "call_back"})
        assert sent.status_code == 302
        pipes.refresh_from_db()
        assert pipes.standing == "call_back"
        api_client.force_authenticate(alice)
        url = reverse(
            "api-v1:home-contractor-detail",
            kwargs={"home_id": alice_home.id, "contractor_id": pipes.id},
        )
        assert api_client.get(url).json()["standing"] == "call_back"
        assert api_client.patch(url, {"standing": "x"}, format="json").status_code == 400
        assert api_client.patch(url, {"standing": ""}, format="json").json()["standing"] == ""

    def test_a_reader_cannot_change_it(self, reader: User, pipes: Contractor) -> None:
        with pytest.raises(PermissionDenied):
            services.update_contractor(reader, pipes, standing="avoid")

    def test_it_never_leaves_in_the_contact_file_nor_to_a_phone(
        self, alice: User, pipes: Contractor
    ) -> None:
        services.update_contractor(alice, pipes, standing="avoid", note="Late twice")
        card = vcard.response(pipes).content.decode()
        assert "Pipes Ltd" in card
        assert "Late twice" in card
        assert "avoid" not in card.lower()
        before = Change.objects.count()
        services.update_contractor(alice, pipes, standing="call_back")
        assert Change.objects.count() == before

    def test_the_last_price_is_the_latest_amount_typed(
        self, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        assert services.last_price_of(pipes) is None
        first = booked_task(alice, alice_home, pipes)
        services.complete(alice, first, on=due_in(-30), actual_cost=Decimal("80.00"))
        newer = services.create_task(
            alice, alice_home, title="Descale", due_on=due_in(-5), contractor=pipes
        )
        newest = services.open_occurrence_of(newer)
        assert newest is not None
        services.complete(alice, newest, on=due_in(-4), actual_cost=Decimal("120.50"))
        unpriced = services.create_task(
            alice, alice_home, title="Look", due_on=due_in(-2), contractor=pipes
        )
        last = services.open_occurrence_of(unpriced)
        assert last is not None
        services.complete(alice, last, on=due_in(-1))
        found = services.last_price_of(pipes)
        assert found is not None
        assert (found.amount, found.on, found.task_title) == (
            Decimal("120.50"),
            due_in(-4),
            "Descale",
        )

    def test_the_sheet_shows_the_last_price_only_when_there_is_one(
        self, client: Client, alice: User, alice_home: Home, pipes: Contractor
    ) -> None:
        client.force_login(alice)
        url = reverse(
            "tasks:contractor-detail",
            kwargs={"home_id": alice_home.id, "contractor_id": pipes.id},
        )
        assert "Last price" not in client.get(url).content.decode()
        occurrence = booked_task(alice, alice_home, pipes)
        services.complete(alice, occurrence, actual_cost=Decimal("99.00"))
        assert "Last price" in client.get(url).content.decode()

    def test_another_home_cannot_read_a_sheet(
        self, client: Client, bob: User, bob_home: Home, alice_home: Home, pipes: Contractor
    ) -> None:
        client.force_login(bob)
        url = reverse(
            "tasks:contractor-detail",
            kwargs={"home_id": alice_home.id, "contractor_id": pipes.id},
        )
        assert client.get(url).status_code == 404


@pytest.fixture
def notified() -> Iterator[None]:
    with override_settings(HOUSECAIRN_NOTIFICATIONS_ENABLED=True, TIME_ZONE="UTC"):
        yield


pytestmark.append(pytest.mark.usefixtures("notified"))


def monday_of(day: datetime.date) -> datetime.date:
    return day - datetime.timedelta(days=day.weekday())


def count(kind: str) -> int:
    return Delivery.objects.filter(kind=kind).count()


class TestBookingReminder:
    def test_one_message_from_six_weeks_before(
        self,
        alice: User,
        alice_home: Home,
        pipes: Contractor,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(alice, days_before=0)
        occurrence = booked_task(alice, alice_home, pipes, days=60)
        due = occurrence.due_on
        assert due is not None
        start = due - datetime.timedelta(days=42)
        assert reminders.dispatch(at(start - datetime.timedelta(days=1), 12)) == 0
        assert reminders.dispatch(at(start, 7, 59)) == 0
        assert reminders.dispatch(at(start, 8)) == 1
        assert reminders.dispatch(at(start + datetime.timedelta(days=3), 8)) == 0
        assert count(Kind.BOOKING) == 1
        ((title, body),) = outbox
        assert title == "HouseCairn: appointment to book"
        assert "Service the boiler" in body
        assert "Pipes" not in body

    def test_nothing_with_an_appointment_without_a_contractor_or_once_late(
        self,
        alice: User,
        alice_home: Home,
        pipes: Contractor,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(alice, days_before=0)
        booked = booked_task(alice, alice_home, pipes, days=50)
        services.set_appointment(alice, booked, due_in(20))
        services.create_task(alice, alice_home, title="Dust", due_on=due_in(50))
        late = booked_task(alice, alice_home, pipes, days=-1)
        assert late.due_on is not None
        reminders.dispatch(at(TODAY, 9))
        assert count(Kind.BOOKING) == 0

    def test_it_follows_who_took_the_task_and_not_a_reader(
        self,
        alice: User,
        member: User,
        reader: User,
        alice_home: Home,
        pipes: Contractor,
        outbox: Any,  # noqa: F811
    ) -> None:
        for person in (alice, member, reader):
            reachable(person, days_before=0)
        occurrence = booked_task(alice, alice_home, pipes, days=30)
        services.take(member, occurrence)
        assert reminders.dispatch(at(TODAY, 9)) >= 1
        who = set(Delivery.objects.filter(kind=Kind.BOOKING).values_list("user_id", flat=True))
        assert who == {member.pk}


class TestWeeklyRecap:
    def late(self, alice: User, home: Home, days: int, title: str = "Gutters") -> Occurrence:
        task = services.create_task(
            alice, home, title=title, due_on=TODAY - datetime.timedelta(days=days)
        )
        occurrence = services.open_occurrence_of(task)
        assert occurrence is not None
        return occurrence

    def test_what_is_late_by_more_than_two_weeks_comes_each_monday(
        self,
        alice: User,
        alice_home: Home,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(alice, days_before=0, digest=True, overdue_recap=True)
        self.late(alice, alice_home, 20)
        monday = monday_of(TODAY)
        reminders.dispatch(at(monday, 7, 59))
        assert count(Kind.RECAP) == 0
        reminders.dispatch(at(monday, 8))
        assert count(Kind.RECAP) == 1
        reminders.dispatch(at(monday + datetime.timedelta(days=2), 9))
        assert count(Kind.RECAP) == 1
        reminders.dispatch(at(monday + datetime.timedelta(days=7), 8))
        assert count(Kind.RECAP) == 2
        recaps = [m for m in outbox if m[0] == "HouseCairn: tasks late for weeks"]
        assert len(recaps) == 2
        assert "Gutters" in recaps[0][1]

    def test_closing_the_task_ends_the_recap(
        self,
        alice: User,
        alice_home: Home,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(alice, days_before=0)
        monday = monday_of(TODAY)
        stale = self.late(alice, alice_home, 22)
        recent = self.late(alice, alice_home, 3, "Recent")
        reminders.dispatch(at(monday, 8))
        assert count(Kind.RECAP) == 1
        assert "Recent" not in outbox[-1][1]
        services.complete(alice, stale)
        reminders.dispatch(at(monday + datetime.timedelta(days=7), 8))
        assert count(Kind.RECAP) == 1
        assert recent.is_open

    def test_the_boundary_is_strictly_more_than_fourteen_days(
        self,
        alice: User,
        alice_home: Home,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(alice, days_before=0)
        monday = monday_of(TODAY)
        task = services.create_task(
            alice, alice_home, title="Edge", due_on=monday - datetime.timedelta(days=14)
        )
        assert services.open_occurrence_of(task) is not None
        reminders.dispatch(at(monday, 8))
        assert count(Kind.RECAP) == 0
        reminders.dispatch(at(monday + datetime.timedelta(days=1), 8))
        assert count(Kind.RECAP) == 1

    def test_a_person_can_turn_it_off(
        self,
        alice: User,
        alice_home: Home,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(alice, days_before=0, overdue_recap=False)
        self.late(alice, alice_home, 30)
        reminders.dispatch(at(monday_of(TODAY), 9))
        assert count(Kind.RECAP) == 0

    def test_quiet_hours_delay_it_and_it_goes_once(
        self,
        alice: User,
        alice_home: Home,
        outbox: Any,  # noqa: F811
    ) -> None:
        reachable(
            alice,
            days_before=0,
            quiet_start=datetime.time(8, 0),
            quiet_end=datetime.time(10, 0),
        )
        self.late(alice, alice_home, 30)
        monday = monday_of(TODAY)
        reminders.dispatch(at(monday, 9))
        assert count(Kind.RECAP) == 0
        reminders.dispatch(at(monday, 10))
        reminders.dispatch(at(monday, 11))
        assert count(Kind.RECAP) == 1

    def test_a_reader_gets_none_and_a_task_taken_goes_to_who_took_it(
        self,
        alice: User,
        member: User,
        reader: User,
        alice_home: Home,
        outbox: Any,  # noqa: F811
    ) -> None:
        for person in (alice, member, reader):
            reachable(person, days_before=0)
        occurrence = self.late(alice, alice_home, 30)
        services.take(member, occurrence)
        reminders.dispatch(at(monday_of(TODAY), 9))
        who = set(Delivery.objects.filter(kind=Kind.RECAP).values_list("user_id", flat=True))
        assert who == {member.pk}

    def test_the_setting_is_in_the_preferences_and_the_api(
        self, api_client: APIClient, alice: User
    ) -> None:
        api_client.force_authenticate(alice)
        url = reverse("api-v1:notification-preferences")
        assert api_client.get(url).json()["overdue_recap"] is True
        assert (
            api_client.patch(url, {"overdue_recap": False}, format="json").json()["overdue_recap"]
            is False
        )
        assert Preference.objects.get(user=alice).overdue_recap is False

    def test_the_form_of_the_preferences_offers_it(self, client: Client, alice: User) -> None:
        client.force_login(alice)
        page = client.get(reverse("notifications:index")).content.decode()
        assert "overdue_recap" in page

"""The sheet of the home: its details, the tasks it suggests, its diagnostics (ADR 0109)."""

import datetime
import json
from collections.abc import Callable

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent
from housecairn.homes import diagnostics, restore, suggestions
from housecairn.homes import services as home_services
from housecairn.homes.models import Diagnostic, DiagnosticKind, Home, Role
from housecairn.rooms.models import Item, Room
from housecairn.sync.models import Change
from housecairn.tasks import task_templates
from housecairn.tasks.models import Attachment, Task
from tests.data_support import archive_bytes, export_data
from tests.test_restore_security import entries, rebuild

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]

D = datetime.date
PDF = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture
def member(
    make_user: Callable[..., User], alice_home: Home, add_member: Callable[..., object]
) -> User:
    user = make_user("member@example.com")
    add_member(alice_home, user, Role.MEMBER)
    return user


def url(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"homes:{name}", kwargs={"home_id": home.id, **kwargs})


def api(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"api-v1:home-{name}", kwargs={"home_id": home.id, **kwargs})


def logged(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


def diagnostic(home: Home, **fields: object) -> Diagnostic:
    return Diagnostic.objects.create(
        home=home, **{"kind": "dpe", "done_on": D(2026, 1, 10), **fields}
    )


class TestDetails:
    def test_an_empty_sheet_says_nothing(self, alice: User, alice_home: Home) -> None:
        page = logged(alice).get(url("detail", alice_home)).content.decode()
        assert "In an emergency" not in page
        assert "Suggested tasks" not in page
        assert "Year built" not in page

    def test_the_details_are_kept_and_shown(self, alice: User, alice_home: Home) -> None:
        home_services.update_home(
            alice,
            alice_home,
            dwelling="house",
            built_year=1987,
            floor_area=120,
            heating="pellets",
            water_shutoff="Under the stairs",
        )
        alice_home.refresh_from_db()
        assert (alice_home.dwelling, alice_home.built_year, alice_home.floor_area) == (
            "house",
            1987,
            120,
        )
        page = logged(alice).get(url("detail", alice_home)).content.decode()
        assert "1987" in page
        assert "120 m²" in page
        assert "Pellets" in page
        assert "In an emergency" in page
        assert "Under the stairs" in page

    def test_the_form_saves_what_is_typed(self, alice: User, alice_home: Home) -> None:
        answer = logged(alice).post(
            url("details", alice_home),
            {"dwelling": "flat", "built_year": "1975", "gas_shutoff": "Kitchen cupboard"},
        )
        assert answer.status_code == 302
        alice_home.refresh_from_db()
        assert alice_home.dwelling == "flat"
        assert alice_home.built_year == 1975
        assert alice_home.gas_shutoff == "Kitchen cupboard"
        assert alice_home.heating == ""

    def test_the_form_refuses_what_makes_no_sense(self, alice: User, alice_home: Home) -> None:
        answer = logged(alice).post(
            url("details", alice_home), {"built_year": "12", "heating": "nuclear"}
        )
        assert answer.status_code == 200
        alice_home.refresh_from_db()
        assert alice_home.built_year is None
        assert alice_home.heating == ""

    def test_a_member_writes_and_a_reader_does_not(
        self, member: User, reader: User, alice_home: Home
    ) -> None:
        assert logged(member).get(url("details", alice_home)).status_code == 200
        assert logged(reader).get(url("details", alice_home)).status_code == 403
        assert (
            logged(reader).post(url("details", alice_home), {"dwelling": "flat"}).status_code == 403
        )
        with pytest.raises(PermissionDenied):
            home_services.update_home(reader, alice_home, dwelling="flat")

    def test_the_sheet_of_another_home_is_a_404(self, bob: User, alice_home: Home) -> None:
        assert logged(bob).get(url("details", alice_home)).status_code == 404

    def test_a_reader_sees_the_sheet_without_a_button(
        self, alice: User, reader: User, alice_home: Home
    ) -> None:
        home_services.update_home(alice, alice_home, heating="gas")
        page = logged(reader).get(url("detail", alice_home)).content.decode()
        assert "Gas" in page
        assert reverse("homes:details", kwargs={"home_id": alice_home.id}) not in page
        assert "Add a diagnostic" not in page
        assert "Add a paper" not in page
        assert "Suggested tasks" not in page


class TestSuggestions:
    def test_what_the_sheet_says_becomes_suggestions(self, alice: User, alice_home: Home) -> None:
        home_services.update_home(
            alice, alice_home, heating="pellets", has_pool=True, sewage="septic", dwelling="flat"
        )
        names = {s.equipment_id: s for s in suggestions.for_home(alice_home)}
        assert set(names) == {"pellet-stove", "pool", "septic-tank"}
        assert names["pool"].tasks >= 1
        assert names["pool"].reason == "You have a swimming pool"

    def test_nothing_is_suggested_without_an_answer(self, alice_home: Home) -> None:
        assert suggestions.for_home(alice_home) == []

    def test_heating_by_electricity_suggests_nothing(self, alice: User, alice_home: Home) -> None:
        home_services.update_home(alice, alice_home, heating="electric", hot_water="solar")
        assert suggestions.for_home(alice_home) == []

    def test_adding_one_makes_its_tasks_and_it_leaves_the_list(
        self, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        home_services.update_home(alice, alice_home, has_pool=True)
        library = task_templates.library()
        titles = {t.title.en for t in library.of_equipment("pool")}
        assert Task.objects.filter(home=alice_home).count() == 0
        answer = logged(alice).post(url("suggestion-add", alice_home, equipment="pool"))
        assert answer.status_code == 302
        made = Task.objects.filter(home=alice_home)
        assert {t.title for t in made} == titles
        assert Item.objects.filter(home=alice_home, room=owner_room).count() == 1
        assert suggestions.for_home(alice_home) == []

    def test_the_page_lists_them_for_a_writer_only(
        self, alice: User, reader: User, alice_home: Home
    ) -> None:
        home_services.update_home(alice, alice_home, has_pool=True)
        assert "Suggested tasks" in logged(alice).get(url("detail", alice_home)).content.decode()
        assert (
            "Suggested tasks" not in logged(reader).get(url("detail", alice_home)).content.decode()
        )

    def test_only_a_suggestion_of_the_home_is_accepted(self, alice: User, alice_home: Home) -> None:
        assert (
            logged(alice).post(url("suggestion-add", alice_home, equipment="pool")).status_code
            == 404
        )
        assert Task.objects.filter(home=alice_home).count() == 0

    def test_a_reader_and_a_stranger_cannot_add(
        self, alice: User, bob: User, reader: User, alice_home: Home
    ) -> None:
        home_services.update_home(alice, alice_home, has_pool=True)
        target = url("suggestion-add", alice_home, equipment="pool")
        assert logged(reader).post(target).status_code == 403
        assert logged(bob).post(target).status_code == 404
        assert Task.objects.filter(home=alice_home).count() == 0


class TestDiagnostics:
    def test_the_end_follows_the_rule_of_the_library(self, alice_home: Home) -> None:
        assert diagnostics.expires_on(diagnostic(alice_home)) == D(2036, 1, 10)
        assert diagnostics.expires_on(diagnostic(alice_home, kind="electricity")) == D(2029, 1, 10)
        assert diagnostics.expires_on(diagnostic(alice_home, kind="gas")) == D(2029, 1, 10)

    @pytest.mark.parametrize(
        ("made", "ends"),
        [
            (D(2012, 12, 31), D(2022, 12, 31)),  # before 2013: ten years, not a legal limit
            (D(2013, 1, 1), D(2022, 12, 31)),
            (D(2015, 5, 1), D(2022, 12, 31)),
            (D(2017, 12, 31), D(2022, 12, 31)),
            (D(2018, 1, 1), D(2024, 12, 31)),
            (D(2019, 5, 1), D(2024, 12, 31)),
            (D(2021, 6, 30), D(2024, 12, 31)),
            (D(2021, 7, 1), D(2031, 7, 1)),
        ],
    )
    def test_a_dpe_made_before_july_2021_ends_at_the_limit_of_the_law(
        self, alice_home: Home, made: datetime.date, ends: datetime.date
    ) -> None:
        assert diagnostics.expires_on(diagnostic(alice_home, done_on=made)) == ends

    def test_an_old_dpe_is_expired_and_its_reminder_is_today(self, alice_home: Home) -> None:
        old = diagnostic(alice_home, done_on=D(2019, 5, 1))
        assert diagnostics.state(old, D(2024, 12, 31)) == diagnostics.SOON
        assert diagnostics.state(old, D(2025, 1, 1)) == diagnostics.EXPIRED
        assert diagnostics.state(old, D(2026, 12, 26)) == diagnostics.EXPIRED
        assert diagnostics.reminder_day(old, D(2026, 12, 26)) == D(2026, 12, 26)
        earlier = diagnostic(alice_home, done_on=D(2015, 5, 1))
        assert diagnostics.state(earlier, D(2022, 12, 31)) == diagnostics.SOON
        assert diagnostics.state(earlier, D(2023, 1, 1)) == diagnostics.EXPIRED
        assert diagnostics.reminder_day(earlier, D(2022, 1, 1)) == D(2022, 11, 1)

    def test_the_limit_of_the_law_is_only_for_a_dpe(self, alice_home: Home) -> None:
        gas = diagnostic(alice_home, kind="gas", done_on=D(2015, 5, 1))
        assert diagnostics.expires_on(gas) == D(2018, 5, 1)

    def test_another_kind_has_no_end(self, alice_home: Home) -> None:
        other = diagnostic(alice_home, kind="other", title="Termites")
        assert diagnostics.expires_on(other) is None
        assert diagnostics.state(other, D(2030, 1, 1)) is None

    def test_valid_soon_expired(self, alice_home: Home) -> None:
        gas = diagnostic(alice_home, kind="gas")  # ends 2029-01-10
        assert diagnostics.state(gas, D(2028, 1, 1)) == diagnostics.VALID
        assert diagnostics.state(gas, D(2028, 12, 1)) == diagnostics.SOON
        assert diagnostics.state(gas, D(2029, 1, 10)) == diagnostics.SOON
        assert diagnostics.state(gas, D(2029, 1, 11)) == diagnostics.EXPIRED

    def test_only_the_newest_of_a_kind_says_when_it_ends(self, alice_home: Home) -> None:
        diagnostic(alice_home, kind="gas", done_on=D(2020, 1, 1))
        diagnostic(alice_home, kind="gas", done_on=D(2026, 1, 1))
        rows = diagnostics.rows_of(alice_home, D(2026, 6, 1))
        assert [r["expires_on"] for r in rows] == [D(2029, 1, 1), None]

    def test_it_is_added_with_its_date(self, alice: User, alice_home: Home) -> None:
        answer = logged(alice).post(
            url("diagnostic-create", alice_home),
            {"kind": "dpe", "done_on": "2026-03-01", "result": "d"},
        )
        assert answer.status_code == 302
        made = Diagnostic.objects.get(home=alice_home)
        assert (made.kind, made.done_on, made.result) == ("dpe", D(2026, 3, 1), "D")
        page = logged(alice).get(url("detail", alice_home)).content.decode()
        assert "Energy performance (DPE)" in page
        assert "valid until" in page
        assert AuditEvent.objects.filter(action="diagnostic.created").exists()

    def test_the_reminder_is_a_task_that_comes_back(
        self, alice: User, alice_home: Home, frozen_today: D
    ) -> None:
        logged(alice).post(
            url("diagnostic-create", alice_home),
            {"kind": "gas", "done_on": "2026-06-01", "remind": "on"},
        )
        task = Task.objects.get(home=alice_home)
        assert "gas installation" in task.title
        assert (task.repeat_unit, task.repeat_interval) == ("year", 3)
        occurrence = task.occurrences.get()
        assert occurrence.due_on == D(2029, 6, 1) - datetime.timedelta(days=60)

    def test_no_reminder_unless_asked(self, alice: User, alice_home: Home) -> None:
        diagnostics.create_diagnostic(alice, alice_home, kind="gas", done_on=D(2026, 6, 1))
        assert Task.objects.filter(home=alice_home).count() == 0

    def test_a_reminder_of_a_diagnostic_without_a_date_is_refused(
        self, alice: User, alice_home: Home
    ) -> None:
        with pytest.raises(ValidationError):
            diagnostics.create_diagnostic(
                alice,
                alice_home,
                kind="other",
                title="Termites",
                done_on=D(2026, 6, 1),
                remind=True,
            )
        assert Diagnostic.objects.count() == 0

    def test_what_makes_no_sense_is_refused(
        self, alice: User, alice_home: Home, frozen_today: D
    ) -> None:
        with pytest.raises(ValidationError) as other:
            diagnostics.create_diagnostic(alice, alice_home, kind="other", done_on=D(2026, 1, 1))
        assert "title" in other.value.message_dict
        with pytest.raises(ValidationError) as future:
            diagnostics.create_diagnostic(alice, alice_home, kind="gas", done_on=D(2027, 1, 1))
        assert "done_on" in future.value.message_dict
        with pytest.raises(ValidationError) as letter:
            diagnostics.create_diagnostic(
                alice, alice_home, kind="dpe", done_on=D(2026, 1, 1), result="H"
            )
        assert "result" in letter.value.message_dict

    def test_the_form_says_what_is_wrong(self, alice: User, alice_home: Home) -> None:
        answer = logged(alice).post(
            url("diagnostic-create", alice_home), {"kind": "other", "done_on": "2026-01-01"}
        )
        assert answer.status_code == 200
        assert "Say what this diagnostic is." in answer.content.decode()
        assert Diagnostic.objects.count() == 0

    def test_it_is_edited_and_deleted(self, alice: User, alice_home: Home) -> None:
        made = diagnostic(alice_home)
        edit = url("diagnostic-edit", alice_home, diagnostic_id=made.id)
        assert logged(alice).get(edit).status_code == 200
        assert (
            logged(alice)
            .post(edit, {"kind": "dpe", "done_on": "2026-02-02", "result": "B"})
            .status_code
            == 302
        )
        made.refresh_from_db()
        assert (made.done_on, made.result) == (D(2026, 2, 2), "B")
        gone = url("diagnostic-delete", alice_home, diagnostic_id=made.id)
        assert logged(alice).get(gone).status_code == 200
        assert logged(alice).post(gone).status_code == 302
        assert Diagnostic.objects.count() == 0
        assert Diagnostic.all_objects.filter(pk=made.pk).exists()

    def test_a_reader_reads_and_does_not_write(self, reader: User, alice_home: Home) -> None:
        made = diagnostic(alice_home)
        page = logged(reader).get(url("detail", alice_home)).content.decode()
        assert "Energy performance (DPE)" in page
        assert "Edit" not in page.split("Diagnostics", 1)[1].split("Papers", 1)[0]
        for name, kwargs in (
            ("diagnostic-create", {}),
            ("diagnostic-edit", {"diagnostic_id": made.id}),
            ("diagnostic-delete", {"diagnostic_id": made.id}),
        ):
            assert logged(reader).get(url(name, alice_home, **kwargs)).status_code == 403
            assert logged(reader).post(url(name, alice_home, **kwargs)).status_code == 403
        assert Diagnostic.objects.count() == 1
        with pytest.raises(PermissionDenied):
            diagnostics.delete_diagnostic(reader, made)

    def test_a_block_with_nothing_in_it_is_not_shown_to_a_reader(
        self, reader: User, alice_home: Home
    ) -> None:
        page = logged(reader).get(url("detail", alice_home)).content.decode()
        assert "Diagnostics" not in page
        assert "Papers" not in page

    def test_another_home_is_a_404(self, bob: User, alice_home: Home, bob_home: Home) -> None:
        made = diagnostic(alice_home)
        client = logged(bob)
        assert client.get(url("diagnostic-create", alice_home)).status_code == 404
        # A diagnostic of one home is not reached through the address of another.
        for name in ("diagnostic-edit", "diagnostic-delete"):
            assert client.get(url(name, bob_home, diagnostic_id=made.id)).status_code == 404
            assert client.post(url(name, bob_home, diagnostic_id=made.id)).status_code == 404
        assert Diagnostic.objects.filter(pk=made.pk).exists()

    def test_the_kind_is_one_of_the_list(self) -> None:
        assert set(DiagnosticKind.values) == {"dpe", "electricity", "gas", "other"}


class TestPapersOfTheHome:
    def test_a_member_keeps_a_paper_with_the_home(self, member: User, alice_home: Home) -> None:
        target = reverse("tasks:home-paper-add", kwargs={"home_id": alice_home.id})
        answer = logged(member).post(
            target,
            {"uploads": SimpleUploadedFile("report.pdf", PDF, "application/pdf"), "kind": "other"},
        )
        assert answer.status_code == 302
        paper = Attachment.objects.get(home=alice_home)
        assert paper.task_id is None
        assert paper.item_id is None
        assert "report.pdf" in logged(member).get(url("detail", alice_home)).content.decode()

    def test_a_reader_reads_it_and_cannot_add(
        self, member: User, reader: User, alice_home: Home
    ) -> None:
        target = reverse("tasks:home-paper-add", kwargs={"home_id": alice_home.id})
        logged(member).post(
            target, {"uploads": SimpleUploadedFile("report.pdf", PDF, "application/pdf")}
        )
        page = logged(reader).get(url("detail", alice_home)).content.decode()
        assert "report.pdf" in page
        assert "Add a paper" not in page
        refused = logged(reader).post(
            target, {"uploads": SimpleUploadedFile("other.pdf", PDF, "application/pdf")}
        )
        assert refused.status_code == 403
        assert Attachment.objects.filter(home=alice_home).count() == 1

    def test_a_stranger_cannot_add_to_the_home(self, bob: User, alice_home: Home) -> None:
        target = reverse("tasks:home-paper-add", kwargs={"home_id": alice_home.id})
        assert logged(bob).get(target).status_code == 404

    def test_a_paper_of_a_task_or_of_an_item_is_not_a_paper_of_the_home(
        self, member: User, alice_home: Home, owner_task: Task, owner_item: Item
    ) -> None:
        def paper(name: str, **owner: object) -> None:
            Attachment.objects.create(
                home=alice_home, name=name, content_type="application/pdf", size_bytes=1, **owner
            )

        paper("task-paper.pdf", task=owner_task)
        paper("item-paper.pdf", item=owner_item)
        paper("home-paper.pdf")
        page = logged(member).get(url("detail", alice_home)).content.decode()
        assert "home-paper.pdf" in page
        assert "task-paper.pdf" not in page
        assert "item-paper.pdf" not in page

    def test_the_paper_of_a_home_is_not_listed_in_another(
        self, member: User, bob: User, alice_home: Home, bob_home: Home
    ) -> None:
        logged(member).post(
            reverse("tasks:home-paper-add", kwargs={"home_id": alice_home.id}),
            {"uploads": SimpleUploadedFile("report.pdf", PDF, "application/pdf")},
        )
        assert "report.pdf" not in logged(bob).get(url("detail", bob_home)).content.decode()


class TestApi:
    def test_the_home_reads_and_writes_its_details(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        api_client.force_authenticate(alice)
        answer = api_client.patch(
            api("detail", alice_home),
            {"heating": "wood", "built_year": 1960, "has_pool": True, "emergency_notes": "Dog"},
            format="json",
        )
        assert answer.status_code == 200
        body = api_client.get(api("detail", alice_home)).json()
        assert (body["heating"], body["built_year"], body["has_pool"]) == ("wood", 1960, True)
        assert body["emergency_notes"] == "Dog"
        assert body["dwelling"] == ""
        assert body["floor_area"] is None

    def test_a_home_is_made_with_its_details(self, api_client: APIClient, alice: User) -> None:
        api_client.force_authenticate(alice)
        answer = api_client.post(
            reverse("api-v1:home-list"),
            {"name": "Cottage", "dwelling": "house", "heating": "oil"},
            format="json",
        )
        assert answer.status_code == 201
        assert Home.objects.get(name="Cottage").heating == "oil"

    def test_what_makes_no_sense_is_a_400(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        api_client.force_authenticate(alice)
        for body in ({"heating": "nuclear"}, {"built_year": 5}, {"floor_area": 0}):
            assert (
                api_client.patch(api("detail", alice_home), body, format="json").status_code == 400
            )

    def test_a_reader_cannot_change_them(
        self, api_client: APIClient, reader: User, alice_home: Home
    ) -> None:
        api_client.force_authenticate(reader)
        assert api_client.patch(api("detail", alice_home), {"heating": "gas"}).status_code == 403
        alice_home.refresh_from_db()
        assert alice_home.heating == ""

    def test_diagnostics_are_listed_made_changed_and_deleted(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        api_client.force_authenticate(alice)
        made = api_client.post(
            api("diagnostic-list", alice_home),
            {"kind": "electricity", "done_on": "2026-01-10", "result": "No anomaly"},
            format="json",
        )
        assert made.status_code == 201
        body = made.json()
        assert body["expires_on"] == "2029-01-10"
        assert body["state"] in {"valid", "soon", "expired"}
        listed = api_client.get(api("diagnostic-list", alice_home)).json()
        assert [row["id"] for row in listed["results"]] == [body["id"]]
        one = api("diagnostic-detail", alice_home, diagnostic_id=body["id"])
        assert api_client.patch(one, {"result": "Minor"}, format="json").json()["result"] == "Minor"
        assert api_client.delete(one).status_code == 204
        assert api_client.get(one).status_code == 404

    def test_a_bad_diagnostic_names_the_field(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        api_client.force_authenticate(alice)
        answer = api_client.post(
            api("diagnostic-list", alice_home),
            {"kind": "other", "done_on": "2026-01-10"},
            format="json",
        )
        assert answer.status_code == 400
        assert "title" in answer.json()

    def test_a_reader_reads_diagnostics_and_a_stranger_sees_none(
        self, api_client: APIClient, reader: User, bob: User, alice_home: Home
    ) -> None:
        made = diagnostic(alice_home)
        one = api("diagnostic-detail", alice_home, diagnostic_id=made.id)
        api_client.force_authenticate(reader)
        assert api_client.get(one).status_code == 200
        assert api_client.delete(one).status_code == 403
        assert (
            api_client.post(
                api("diagnostic-list", alice_home), {"kind": "gas", "done_on": "2026-01-01"}
            ).status_code
            == 403
        )
        api_client.force_authenticate(bob)
        assert api_client.get(one).status_code == 404
        assert api_client.get(api("diagnostic-list", alice_home)).status_code == 404
        assert Diagnostic.objects.filter(pk=made.pk).exists()

    def test_suggestions_are_listed_and_followed(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        api_client.force_authenticate(alice)
        home_services.update_home(alice, alice_home, has_pool=True)
        listed = api_client.get(api("suggestions", alice_home)).json()
        assert [row["equipment_id"] for row in listed] == ["pool"]
        refused = api_client.post(
            api("suggestions", alice_home), {"equipment": "boiler"}, format="json"
        )
        assert refused.status_code == 400
        done = api_client.post(api("suggestions", alice_home), {"equipment": "pool"}, format="json")
        assert done.status_code == 201
        assert done.json()["tasks"] >= 1
        assert api_client.get(api("suggestions", alice_home)).json() == []

    def test_a_reader_reads_suggestions_and_cannot_follow_them(
        self, api_client: APIClient, alice: User, reader: User, bob: User, alice_home: Home
    ) -> None:
        home_services.update_home(alice, alice_home, has_pool=True)
        api_client.force_authenticate(reader)
        assert api_client.get(api("suggestions", alice_home)).status_code == 200
        assert (
            api_client.post(
                api("suggestions", alice_home), {"equipment": "pool"}, format="json"
            ).status_code
            == 403
        )
        api_client.force_authenticate(bob)
        assert api_client.get(api("suggestions", alice_home)).status_code == 404


class TestTheArchive:
    def test_the_sheet_and_the_diagnostics_come_back_with_a_restore(
        self, alice: User, alice_home: Home
    ) -> None:
        home_services.update_home(
            alice,
            alice_home,
            dwelling="house",
            built_year=1999,
            heating="gas",
            has_pool=True,
            water_shutoff="Cellar",
        )
        diagnostic(alice_home, result="C")
        data = archive_bytes(alice_home)
        exported = export_data(data)
        assert exported["home"]["built_year"] == 1999
        assert exported["home"]["water_shutoff"] == "Cellar"
        assert [row["result"] for row in exported["diagnostics"]] == ["C"]
        home_services.erase_home(alice_home)
        restored = restore.restore_bytes(alice, data).home
        assert (restored.dwelling, restored.built_year, restored.heating) == ("house", 1999, "gas")
        assert restored.has_pool is True
        assert restored.water_shutoff == "Cellar"
        assert Diagnostic.objects.get(home=restored).result == "C"

    def test_a_restore_records_no_change_for_the_diagnostics(
        self, alice: User, alice_home: Home
    ) -> None:
        diagnostic(alice_home)
        data = archive_bytes(alice_home)
        home_services.erase_home(alice_home)
        restored = restore.restore_bytes(alice, data).home
        entities = set(Change.objects.filter(home=restored).values_list("entity", flat=True))
        assert "homes.home" in entities
        assert "homes.diagnostic" not in entities
        assert Diagnostic.objects.filter(home=restored).count() == 1

    def test_a_copy_has_its_own_diagnostics(self, alice: User, alice_home: Home) -> None:
        diagnostic(alice_home)
        data = archive_bytes(alice_home)
        copy = restore.restore_bytes(alice, data, as_copy=True).home
        assert Diagnostic.objects.filter(home=copy).count() == 1
        assert Diagnostic.objects.filter(home=alice_home).count() == 1

    def test_an_archive_of_before_has_an_empty_sheet(self, alice: User, alice_home: Home) -> None:
        home_services.update_home(alice, alice_home, heating="gas", has_pool=True)
        files = entries(archive_bytes(alice_home))
        document = json.loads(files["data/homes.json"])
        for name in list(document["home"]):
            if name in {"dwelling", "built_year", "floor_area", "heating", "hot_water", "sewage"}:
                del document["home"][name]
            if name in {"has_pool", "water_shutoff", "electricity_panel", "gas_shutoff"}:
                del document["home"][name]
            if name == "emergency_notes":
                del document["home"][name]
        del document["sections"]["diagnostics"]
        files["data/homes.json"] = json.dumps(document).encode()
        home_services.erase_home(alice_home)
        restored = restore.restore_bytes(alice, rebuild(files)).home
        assert restored.heating == ""
        assert restored.built_year is None
        assert restored.has_pool is False
        assert Diagnostic.objects.filter(home=restored).count() == 0

    def test_a_bad_value_in_the_sheet_refuses_the_archive(
        self, alice: User, alice_home: Home
    ) -> None:
        files = entries(archive_bytes(alice_home))
        document = json.loads(files["data/homes.json"])
        document["home"]["heating"] = "nuclear"
        files["data/homes.json"] = json.dumps(document).encode()
        with pytest.raises(restore.ArchiveRefusedError):
            restore.restore_bytes(alice, rebuild(files))

"""Reception of the works and projects to start from (docs/adr/0111).

The reception keeps a date, an insurer and an attestation (a paper of the home), and makes the
reminders of the warranties that follow; a start makes a project with its first dated tasks.
Here are the rules, the rights, the isolation between homes and the way out (erasure, export,
restore of an archive of before, the sync API).
"""

import datetime
import io
import zipfile
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import translation
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent
from housecairn.homes import archive_versions
from housecairn.homes.models import Home
from housecairn.projects import changelog, services, starts, warranties
from housecairn.projects.models import Project, ProjectTask
from housecairn.sync import rows as sync_rows
from housecairn.tasks import services as task_services
from housecairn.tasks.models import Attachment, PaperKind, Task
from tests.data_support import export_data
from tests.rooms_support import upload
from tests.tasks_fixtures import PDF, TODAY

pytest_plugins = ("tests.rooms_fixtures", "tests.tasks_fixtures", "tests.projects_fixtures")
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]

RECEIVED = datetime.date(2026, 6, 1)


def url(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"projects:{name}", kwargs={"home_id": home.id, **kwargs})


def api(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"api-v1:home-{name}", kwargs={"home_id": home.id, **kwargs})


def reminders(project: Project) -> dict[int, ProjectTask]:
    links = ProjectTask.objects.filter(project=project, warranty_years__isnull=False)
    return {link.warranty_years: link for link in links.select_related("task")}  # type: ignore[misc]


def due_of(task: Task) -> datetime.date | None:
    occurrence = task_services.open_occurrence_of(task)
    return None if occurrence is None else occurrence.due_on


@pytest.fixture
def received(alice: User, living_room_project: Project) -> Project:
    return services.receive_works(
        alice,
        living_room_project,
        received_on=RECEIVED,
        insurer="Mutual A",
        attestation=upload(PDF, "attestation.pdf", "application/pdf"),
    )


class TestReceiving:
    def test_the_reception_keeps_the_date_the_insurer_and_the_attestation(
        self, alice: User, alice_home: Home, received: Project
    ) -> None:
        received.refresh_from_db()
        assert (received.received_on, received.warranty_insurer) == (RECEIVED, "Mutual A")
        paper = received.attestation
        assert paper is not None
        # A paper of the home, of the type warranty: the one mechanism of files (ADR 0106).
        assert (paper.task_id, paper.item_id, paper.kind) == (None, None, PaperKind.WARRANTY)
        assert paper in task_services.attachments_of(alice_home)

    def test_each_warranty_still_running_is_a_task_of_the_project_a_month_before_its_end(
        self, received: Project
    ) -> None:
        found = reminders(received)
        assert sorted(found) == [1, 2, 10]
        for years, link in found.items():
            end = datetime.date(2026 + years, 6, 1)
            assert due_of(link.task) == end - datetime.timedelta(days=warranties.LEAD_DAYS)
            assert link.task.title.endswith(f": {received.title}")
            assert "Service-Public.fr" in link.task.notes
            assert "Dec. 26, 2026" in link.task.notes
        assert (
            found[10].task.title
            == f"Ten-year warranty (structure) ends on June 1, 2036: {received.title}"
        )

    def test_a_warranty_already_ended_has_no_reminder_and_one_near_its_end_is_due_today(
        self, alice: User, living_room_project: Project
    ) -> None:
        # Received on 10 June 2025: the one-year warranty ended on 10 June 2026, five days ago.
        services.receive_works(alice, living_room_project, received_on=datetime.date(2025, 6, 10))
        assert sorted(reminders(living_room_project)) == [2, 10]
        # Received on 20 June 2025: the one-year warranty ends in five days, so its reminder
        # cannot be a month before: it is due today, not in the past.
        services.receive_works(alice, living_room_project, received_on=datetime.date(2025, 6, 20))
        found = reminders(living_room_project)
        assert sorted(found) == [1, 2, 10]
        assert due_of(found[1].task) == TODAY

    def test_the_29th_of_february_ends_on_the_28th(self) -> None:
        assert warranties.ends_on(datetime.date(2028, 2, 29), 1) == datetime.date(2029, 2, 28)
        assert warranties.ends_on(datetime.date(2028, 2, 29), 10) == datetime.date(2038, 2, 28)

    def test_a_term_unticked_has_no_reminder(
        self, alice: User, living_room_project: Project
    ) -> None:
        services.receive_works(alice, living_room_project, received_on=RECEIVED, terms=[10])
        assert sorted(reminders(living_room_project)) == [10]

    def test_the_title_of_a_reminder_fits_a_task_whatever_the_name_of_the_project(
        self, alice: User, alice_home: Home
    ) -> None:
        project = services.create_project(alice, alice_home, title="x" * 200)
        services.receive_works(alice, project, received_on=RECEIVED)
        assert all(len(link.task.title) <= 200 for link in reminders(project).values())

    def test_the_title_of_a_reminder_in_french_is_one_sentence_with_one_colon(
        self, alice: User, alice_home: Home
    ) -> None:
        project = services.create_project(alice, alice_home, title="Rénovation du salon")
        with translation.override("fr"):
            title = warranties.title(1, datetime.date(2027, 6, 1), project.title)
        assert (
            title
            == "Garantie de parfait achèvement (1 an), fin le 1 juin 2027 : Rénovation du salon"
        )
        assert title.count(":") == 1

    def test_a_date_in_the_future_or_a_term_not_offered_is_refused(
        self, alice: User, living_room_project: Project
    ) -> None:
        with pytest.raises(ValidationError) as future:
            services.receive_works(
                alice, living_room_project, received_on=TODAY + datetime.timedelta(days=1)
            )
        assert "received_on" in future.value.message_dict
        with pytest.raises(ValidationError) as odd:
            services.receive_works(alice, living_room_project, received_on=RECEIVED, terms=[3])
        assert "terms" in odd.value.message_dict
        living_room_project.refresh_from_db()
        assert living_room_project.received_on is None
        assert not reminders(living_room_project)

    def test_an_attestation_that_is_not_a_document_leaves_the_project_untouched(
        self, alice: User, living_room_project: Project
    ) -> None:
        with pytest.raises(ValidationError):
            services.receive_works(
                alice,
                living_room_project,
                received_on=RECEIVED,
                attestation=upload(
                    b"MZ\x90\x00\x03\x00\x00\x00 an executable", "x.exe", "application/octet-stream"
                ),
            )
        living_room_project.refresh_from_db()
        assert living_room_project.received_on is None
        assert not Attachment.objects.exists()

    def test_the_reception_is_in_the_audit_log_without_the_insurer(self, received: Project) -> None:
        event = AuditEvent.objects.get(action="project.received")
        assert "Mutual A" not in str(event.__dict__)


class TestCorrecting:
    def test_a_new_date_moves_the_reminders_that_are_open_and_leaves_the_one_done(
        self, alice: User, received: Project
    ) -> None:
        found = reminders(received)
        done = task_services.open_occurrence_of(found[1].task)
        assert done is not None
        task_services.complete(alice, done)
        services.receive_works(alice, received, received_on=datetime.date(2026, 6, 10))
        moved = reminders(received)
        assert moved[2].pk == found[2].pk
        assert due_of(moved[2].task) == datetime.date(2028, 6, 10) - datetime.timedelta(days=30)
        assert due_of(moved[10].task) == datetime.date(2036, 6, 10) - datetime.timedelta(days=30)
        assert due_of(moved[1].task) is None  # done: kept, not reopened
        assert "June 10, 2027" in moved[1].task.title

    def test_unticking_a_term_removes_its_open_reminder_and_keeps_a_done_one_out_of_the_project(
        self, alice: User, received: Project
    ) -> None:
        found = reminders(received)
        done = task_services.open_occurrence_of(found[1].task)
        assert done is not None
        task_services.complete(alice, done)
        services.receive_works(alice, received, received_on=RECEIVED, terms=[10])
        assert sorted(reminders(received)) == [10]
        assert not Task.objects.filter(pk=found[2].task_id).exists()
        assert Task.objects.filter(pk=found[1].task_id).exists()
        assert not ProjectTask.objects.filter(task=found[1].task).exists()

    def test_a_reminder_deleted_from_the_to_do_list_is_made_again_when_its_term_is_ticked(
        self, alice: User, received: Project
    ) -> None:
        found = reminders(received)
        task_services.delete_task(alice, found[2].task)
        # The form no longer offers the term of a reminder that is gone.
        assert sorted(
            ProjectTask.objects.filter(
                project=received, warranty_years__isnull=False, task__deleted_at__isnull=True
            ).values_list("warranty_years", flat=True)
        ) == [1, 10]
        services.receive_works(alice, received, received_on=RECEIVED, terms=[1, 2, 10])
        again = reminders(received)
        assert sorted(again) == [1, 2, 10]
        assert again[2].task.deleted_at is None
        assert again[2].pk != found[2].pk
        assert due_of(again[2].task) == datetime.date(2028, 6, 1) - datetime.timedelta(days=30)

    def test_a_new_attestation_replaces_the_old_one_and_erases_its_file(
        self, alice: User, received: Project, django_capture_on_commit_callbacks: Callable[..., Any]
    ) -> None:
        old = received.attestation
        assert old is not None
        path = Path(old.file.path)
        assert path.exists()
        with django_capture_on_commit_callbacks(execute=True):
            services.receive_works(
                alice, received, received_on=RECEIVED, attestation=upload(PDF, "new.pdf")
            )
        assert received.attestation_id != old.pk
        assert not path.exists()
        assert not Attachment.objects.filter(pk=old.pk).exists()

    def test_a_correction_without_a_file_keeps_the_attestation(
        self, alice: User, received: Project
    ) -> None:
        before = received.attestation_id
        services.receive_works(alice, received, received_on=RECEIVED, insurer="Mutual B")
        received.refresh_from_db()
        assert (received.attestation_id, received.warranty_insurer) == (before, "Mutual B")

    def test_taking_the_reception_back_forgets_it_and_erases_the_file(
        self, alice: User, received: Project, django_capture_on_commit_callbacks: Callable[..., Any]
    ) -> None:
        paper = received.attestation
        assert paper is not None
        path = Path(paper.file.path)
        with django_capture_on_commit_callbacks(execute=True):
            services.clear_reception(alice, received)
        received.refresh_from_db()
        assert (received.received_on, received.warranty_insurer, received.attestation_id) == (
            None,
            "",
            None,
        )
        assert not reminders(received)
        assert not path.exists()

    def test_deleting_the_project_erases_the_attestation(
        self, alice: User, received: Project, django_capture_on_commit_callbacks: Callable[..., Any]
    ) -> None:
        paper = received.attestation
        assert paper is not None
        path = Path(paper.file.path)
        with django_capture_on_commit_callbacks(execute=True):
            services.delete_project(alice, received)
        assert not Attachment.objects.filter(pk=paper.pk).exists()
        assert not path.exists()

    def test_deleting_the_paper_itself_leaves_the_project_without_one(
        self, alice: User, received: Project
    ) -> None:
        paper = received.attestation
        assert paper is not None
        task_services.delete_attachment(alice, paper)
        assert services.attestation_of(received) is None

    def test_a_term_is_reminded_once_per_project(self, received: Project, alice_home: Home) -> None:
        task = Task.objects.create(home=alice_home, title="Twin")
        with pytest.raises(IntegrityError), transaction.atomic():
            ProjectTask.objects.create(
                home=alice_home, project=received, task=task, warranty_years=1
            )


class TestRights:
    def test_a_reader_cannot_record_or_take_back_a_reception(
        self, reader: User, received: Project, living_room_project: Project
    ) -> None:
        with pytest.raises(PermissionDenied):
            services.receive_works(reader, living_room_project, received_on=RECEIVED)
        with pytest.raises(PermissionDenied):
            services.clear_reception(reader, received)

    def test_a_member_may(self, member: User, living_room_project: Project) -> None:
        services.receive_works(member, living_room_project, received_on=RECEIVED)
        assert reminders(living_room_project)


class TestScreens:
    def page(self, client: Client, home: Home, project: Project) -> str:
        return client.get(url("detail", home, project_id=project.id)).content.decode()

    def test_a_project_with_no_accepted_quote_shows_no_block_to_anyone(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        assert "Reception of the works" not in self.page(signed_in, alice_home, living_room_project)

    def test_an_accepted_quote_offers_the_reception_to_who_may_write_only(
        self,
        client: Client,
        alice: User,
        reader: User,
        alice_home: Home,
        living_room_project: Project,
        quote: object,
    ) -> None:
        labour = living_room_project.lines.get(label="Painter")
        services.accept_quote(alice, quote, labour)  # type: ignore[arg-type]
        client.force_login(alice)
        html = self.page(client, alice_home, living_room_project)
        assert "Record the reception of the works" in html
        assert url("reception", alice_home, project_id=living_room_project.id) in html
        client.force_login(reader)
        assert "Reception of the works" not in self.page(client, alice_home, living_room_project)

    def test_a_received_project_shows_the_block_to_a_reader_without_buttons(
        self, client: Client, reader: User, alice_home: Home, received: Project
    ) -> None:
        client.force_login(reader)
        html = self.page(client, alice_home, received)
        assert "Reception of the works" in html
        assert "Mutual A" in html
        assert "attestation.pdf" not in html  # the paper has a generic name
        assert "Attestation of the contractor&#x27;s insurance" in html
        assert "June 1, 2036" in html
        assert "Edit the reception" not in html
        assert "Take the reception back" not in html

    def test_the_form_records_the_reception_and_its_reminders(
        self,
        signed_in: Client,
        alice_home: Home,
        living_room_project: Project,
    ) -> None:
        address = url("reception", alice_home, project_id=living_room_project.id)
        form = signed_in.get(address).content.decode()
        assert 'name="terms"' in form
        assert form.count('name="terms"') == 3
        response = signed_in.post(
            address,
            {
                "received_on": "2026-06-01",
                "insurer": "Mutual A",
                "terms": ["2", "10"],
                "attestation": upload(PDF, "a.pdf", "application/pdf"),
            },
        )
        assert response.status_code == 302
        living_room_project.refresh_from_db()
        assert living_room_project.received_on == RECEIVED
        assert sorted(reminders(living_room_project)) == [2, 10]
        assert living_room_project.attestation is not None

    def test_the_form_comes_back_filled_in_when_the_reception_is_corrected(
        self, signed_in: Client, alice_home: Home, received: Project
    ) -> None:
        html = signed_in.get(url("reception", alice_home, project_id=received.id)).content.decode()
        assert 'value="2026-06-01"' in html
        assert 'value="Mutual A"' in html
        assert html.count("checked") == 3
        assert "A new file replaces it." in html

    def test_a_bad_date_comes_back_with_its_error_and_changes_nothing(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        response = signed_in.post(
            url("reception", alice_home, project_id=living_room_project.id),
            {"received_on": "2999-01-01"},
        )
        assert response.status_code == 200
        assert "The reception cannot be in the future." in response.content.decode()
        living_room_project.refresh_from_db()
        assert living_room_project.received_on is None

    def test_taking_it_back_asks_first(
        self, signed_in: Client, alice_home: Home, received: Project
    ) -> None:
        address = url("reception-remove", alice_home, project_id=received.id)
        assert signed_in.get(address).status_code == 200
        received.refresh_from_db()
        assert received.received_on == RECEIVED
        assert signed_in.post(address).status_code == 302
        received.refresh_from_db()
        assert received.received_on is None

    def test_there_is_nothing_to_take_back_before_a_reception(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        address = url("reception-remove", alice_home, project_id=living_room_project.id)
        assert signed_in.get(address).status_code == 404

    def test_a_reader_gets_403_on_the_form_and_on_the_removal(
        self, client: Client, reader: User, alice_home: Home, received: Project
    ) -> None:
        client.force_login(reader)
        for name in ("reception", "reception-remove"):
            address = url(name, alice_home, project_id=received.id)
            assert client.get(address).status_code == 403
            assert client.post(address).status_code == 403
        received.refresh_from_db()
        assert received.received_on == RECEIVED

    def test_another_home_cannot_see_the_form_or_the_attestation(
        self,
        client: Client,
        bob: User,
        bob_home: Home,
        alice_home: Home,
        received: Project,
    ) -> None:
        client.force_login(bob)
        assert received.attestation is not None
        for home in (alice_home, bob_home):
            for name in ("reception", "reception-remove"):
                address = url(name, home, project_id=received.id)
                assert client.get(address).status_code == 404
                assert client.post(address, {"received_on": "2026-01-01"}).status_code == 404
            paper = reverse(
                "tasks:attachment",
                kwargs={"home_id": home.id, "attachment_id": received.attestation.id},
            )
            assert client.get(paper).status_code == 404

    def test_the_attestation_opens_for_a_member_of_the_home(
        self, signed_in: Client, alice_home: Home, received: Project
    ) -> None:
        assert received.attestation is not None
        response = signed_in.get(
            reverse(
                "tasks:attachment",
                kwargs={"home_id": alice_home.id, "attachment_id": received.attestation.id},
            )
        )
        assert response.status_code == 200


class TestApi:
    @pytest.fixture
    def client_of_alice(self, api_client: APIClient, alice: User) -> APIClient:
        api_client.force_authenticate(alice)
        return api_client

    def test_the_project_shows_its_reception_and_does_not_take_it_by_patch(
        self,
        client_of_alice: APIClient,
        alice_home: Home,
        received: Project,
    ) -> None:
        address = api("project-detail", alice_home, project_id=received.id)
        body = client_of_alice.get(address).json()
        assert (body["received_on"], body["warranty_insurer"]) == ("2026-06-01", "Mutual A")
        assert body["attestation"] == str(received.attestation_id)
        client_of_alice.patch(
            address, {"received_on": "2020-01-01", "warranty_insurer": "x"}, format="json"
        )
        received.refresh_from_db()
        assert (received.received_on, received.warranty_insurer) == (RECEIVED, "Mutual A")

    def test_a_deleted_attestation_is_null_in_the_project(
        self, client_of_alice: APIClient, alice: User, alice_home: Home, received: Project
    ) -> None:
        assert received.attestation is not None
        task_services.delete_attachment(alice, received.attestation)
        body = client_of_alice.get(api("project-detail", alice_home, project_id=received.id)).json()
        assert body["attestation"] is None

    def test_posting_the_reception_records_it_and_deleting_takes_it_back(
        self, client_of_alice: APIClient, alice_home: Home, living_room_project: Project
    ) -> None:
        address = api("project-reception", alice_home, project_id=living_room_project.id)
        response = client_of_alice.post(
            address, {"received_on": "2026-06-01", "terms": [10]}, format="json"
        )
        assert response.status_code == 200
        assert response.json()["received_on"] == "2026-06-01"
        assert sorted(reminders(living_room_project)) == [10]
        sent = client_of_alice.post(
            address,
            {
                "received_on": "2026-06-01",
                "insurer": "Mutual A",
                "attestation": upload(PDF, "a.pdf", "application/pdf"),
            },
            format="multipart",
        )
        assert sent.status_code == 200
        assert sent.json()["attestation"] is not None
        assert sorted(reminders(living_room_project)) == [1, 2, 10]
        assert client_of_alice.delete(address).json()["received_on"] is None
        assert not reminders(living_room_project)

    def test_taking_back_a_reception_that_was_never_made_is_a_404_and_leaves_no_trace(
        self, client_of_alice: APIClient, alice_home: Home, living_room_project: Project
    ) -> None:
        address = api("project-reception", alice_home, project_id=living_room_project.id)
        before = AuditEvent.objects.count()
        assert client_of_alice.delete(address).status_code == 404
        assert AuditEvent.objects.count() == before

    def test_a_bad_body_is_a_400(
        self, client_of_alice: APIClient, alice_home: Home, living_room_project: Project
    ) -> None:
        address = api("project-reception", alice_home, project_id=living_room_project.id)
        assert client_of_alice.post(address, {}, format="json").status_code == 400
        assert (
            client_of_alice.post(address, {"received_on": "2999-01-01"}, format="json").status_code
            == 400
        )
        assert (
            client_of_alice.post(
                address, {"received_on": "2026-06-01", "terms": [3]}, format="json"
            ).status_code
            == 400
        )

    def test_a_reader_gets_403_and_another_home_404(
        self,
        api_client: APIClient,
        reader: User,
        bob: User,
        alice_home: Home,
        received: Project,
    ) -> None:
        address = api("project-reception", alice_home, project_id=received.id)
        api_client.force_authenticate(reader)
        assert (
            api_client.post(address, {"received_on": "2026-01-01"}, format="json").status_code
            == 403
        )
        assert api_client.delete(address).status_code == 403
        api_client.force_authenticate(bob)
        assert (
            api_client.post(address, {"received_on": "2026-01-01"}, format="json").status_code
            == 404
        )
        assert api_client.delete(address).status_code == 404
        received.refresh_from_db()
        assert received.received_on == RECEIVED


class TestWayOut:
    def test_the_export_holds_the_reception_and_the_attestation(
        self, client: Client, alice: User, alice_home: Home, received: Project
    ) -> None:
        client.force_login(alice)
        response = client.post(reverse("homes:export", kwargs={"home_id": alice_home.id}))
        streamed = b"".join(response.streaming_content)  # type: ignore[attr-defined]
        archive = zipfile.ZipFile(io.BytesIO(streamed))
        data = export_data(archive)
        project = next(p for p in data["projects"] if p["id"] == str(received.id))
        assert (project["received_on"], project["warranty_insurer"]) == ("2026-06-01", "Mutual A")
        assert project["attestation"] == str(received.attestation_id)
        paper = next(a for a in data["attachments"] if a["id"] == project["attestation"])
        assert archive.read(paper["file"]) == PDF
        marked = [t for t in data["project_tasks"] if t["warranty_years"] is not None]
        assert sorted(t["warranty_years"] for t in marked) == [1, 2, 10]

    def test_an_archive_of_before_restores_as_works_not_received(self) -> None:
        for version in (2, 3, 4):
            added = archive_versions.ADDED[version]
            assert set(added["projects"]) == {"received_on", "warranty_insurer", "attestation"}
            assert set(added["project_tasks"]) == {"warranty_years"}
        rows = {"projects": [{"id": "p"}], "project_tasks": [{"id": "t"}]}
        archive_versions.fill_missing(4, rows)
        assert rows["projects"] == [
            {"id": "p", "received_on": None, "warranty_insurer": "", "attestation": None}
        ]
        assert rows["project_tasks"] == [{"id": "t", "warranty_years": None}]

    def test_the_sync_protocol_does_not_carry_the_reception(self) -> None:
        carried = {f.name for f in changelog.carried_fields(Project)}
        assert not carried & {"received_on", "warranty_insurer", "attestation"}
        assert "warranty_years" not in {f.name for f in changelog.carried_fields(ProjectTask)}
        assert sync_rows.spec_of(Project).skip >= {"received_on", "attestation"}
        assert sync_rows.spec_of(ProjectTask).skip == {"warranty_years"}


class TestStarts:
    def test_the_starts_are_dated_tasks_with_no_rule_of_a_country(self) -> None:
        assert [s.slug for s in starts.STARTS] == ["moving-in", "preparing-the-sale"]
        for start in starts.STARTS:
            assert start.steps
            assert all(step.days > 0 for step in start.steps)
        assert starts.start_named("moving-in") is starts.STARTS[0]
        assert starts.start_named("nope") is None
        assert starts.start_named(None) is None

    def test_a_project_from_a_start_has_its_tasks_planned_from_today(
        self, alice: User, alice_home: Home
    ) -> None:
        start = starts.STARTS[0]
        project = services.create_project_from_start(
            alice, alice_home, start, title="Our new flat", budget=Decimal("100")
        )
        planned = {link.task.title: due_of(link.task) for link in services.tasks_of(project)}
        assert planned == {
            str(step.title): TODAY + datetime.timedelta(days=step.days) for step in start.steps
        }
        assert AuditEvent.objects.filter(action="project.from_template").exists()

    def test_a_start_made_by_a_reader_makes_nothing(self, reader: User, alice_home: Home) -> None:
        with pytest.raises(PermissionDenied):
            services.create_project_from_start(reader, alice_home, starts.STARTS[0], title="x")
        assert not Project.objects.filter(title="x").exists()
        assert not Task.objects.exists()

    def test_the_form_offers_the_starts_and_fills_the_chosen_one(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        plain = signed_in.get(url("create", alice_home)).content.decode()
        assert "Start from a template" in plain
        assert "?start=moving-in" in plain
        assert "?start=preparing-the-sale" in plain
        chosen = signed_in.get(url("create", alice_home) + "?start=moving-in").content.decode()
        assert 'value="Moving in"' in chosen
        assert "Change the locks" in chosen
        assert 'name="start" value="moving-in"' in chosen
        assert "Start from a template" not in chosen

    def test_an_unknown_start_is_ignored(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(url("create", alice_home) + "?start=<script>").content.decode()
        assert "<script>" not in html
        assert "Start from a template" in html

    def test_the_choice_keeps_where_the_person_comes_from(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(
            url("create", alice_home) + "?next=/h/" + str(alice_home.id) + "/projects/"
        ).content.decode()
        assert "next=%2Fh%2F" in html or "next=/h/" in html

    def test_posting_the_form_with_a_start_makes_the_project_and_its_tasks(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        response = signed_in.post(
            url("create", alice_home),
            {
                "title": "Selling",
                "status": "idea",
                "priority": "normal",
                "start": "preparing-the-sale",
            },
        )
        assert response.status_code == 302
        project = Project.objects.get(title="Selling")
        assert len(services.tasks_of(project)) == len(starts.STARTS[1].steps)

    def test_posting_without_a_start_or_with_an_unknown_one_makes_no_task(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        for body in ({}, {"start": "nope"}):
            signed_in.post(
                url("create", alice_home),
                {"title": f"Plain {len(body)}", "status": "idea", "priority": "normal", **body},
            )
        assert Project.objects.filter(title__startswith="Plain").count() == 2
        assert not Task.objects.exists()

    def test_a_reader_cannot_start_a_project(
        self, client: Client, reader: User, alice_home: Home
    ) -> None:
        client.force_login(reader)
        address = url("create", alice_home) + "?start=moving-in"
        assert client.get(address).status_code == 403
        assert (
            client.post(url("create", alice_home), {"title": "x", "start": "moving-in"}).status_code
            == 403
        )

    def test_another_home_gets_nothing(self, client: Client, bob: User, alice_home: Home) -> None:
        client.force_login(bob)
        assert client.get(url("create", alice_home) + "?start=moving-in").status_code == 404


def test_an_adder_of_years_never_goes_backwards() -> None:
    day = datetime.date(2026, 6, 1)
    assert all(warranties.ends_on(day, y) > day for y in (1, 2, 10))

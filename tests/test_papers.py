"""Papers: the files kept with a piece of equipment, a home or the proof of a time done
(docs/adr/0106). The checks on content, size and names are those of `test_tasks_files.py`;
here are the targets, the rights, the isolation between homes and the way out (erasure,
export, restore of an archive of before)."""

import io
import re
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.homes.models import Home
from housecairn.rooms import conf
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item, Room
from housecairn.sync import rows as sync_rows
from housecairn.tasks import services
from housecairn.tasks.models import (
    MAX_ATTACHMENTS_PER_TASK,
    Attachment,
    Occurrence,
    PaperKind,
    Task,
)
from tests.data_support import export_data
from tests.rooms_support import upload
from tests.tasks_fixtures import PDF

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]


def url(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"tasks:{name}", kwargs={"home_id": home.id, **kwargs})


def item_page(home: Home, item: Item) -> str:
    return reverse("rooms:item-detail", kwargs={"home_id": home.id, "item_id": item.id})


def api(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"api-v1:home-{name}", kwargs={"home_id": home.id, **kwargs})


class TestTargets:
    def test_a_paper_of_an_item(self, alice: User, owner_item: Item) -> None:
        paper = services.add_attachment(
            alice, None, item=owner_item, upload=upload(PDF, "invoice.pdf"), kind="invoice"
        )
        assert (paper.task_id, paper.item_id, paper.home_id) == (
            None,
            owner_item.id,
            owner_item.home_id,
        )
        assert paper.kind == PaperKind.INVOICE
        assert services.papers_of_item(owner_item) == [paper]

    def test_a_paper_of_the_home(self, alice: User, alice_home: Home) -> None:
        paper = services.add_attachment(alice, None, home=alice_home, upload=upload(PDF))
        assert (paper.task_id, paper.item_id) == (None, None)
        assert paper in services.attachments_of(alice_home)

    def test_a_task_and_an_item_together_are_refused(
        self, alice: User, owner_task: Task, owner_item: Item
    ) -> None:
        with pytest.raises(ValidationError):
            services.add_attachment(alice, owner_task, item=owner_item, upload=upload(PDF))
        assert not Attachment.objects.exists()

    def test_the_database_refuses_both_and_an_occurrence_without_task(
        self, alice: User, owner_task: Task, owner_item: Item, owner_occurrence: Occurrence
    ) -> None:
        fields = {"home": owner_task.home, "name": "x", "content_type": "a/b", "size_bytes": 1}
        for extra in (
            {"task": owner_task, "item": owner_item},
            {"item": owner_item, "occurrence": owner_occurrence},
        ):
            with pytest.raises(IntegrityError), transaction.atomic():
                Attachment.objects.create(**fields, **extra)

    def test_an_unknown_type_is_refused(self, alice: User, owner_item: Item) -> None:
        with pytest.raises(ValidationError):
            services.add_attachment(
                alice, None, item=owner_item, upload=upload(PDF), kind="contract"
            )

    def test_the_count_limit_is_per_target(
        self, alice: User, owner_item: Item, owner_task: Task
    ) -> None:
        for _ in range(MAX_ATTACHMENTS_PER_TASK):
            services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        with pytest.raises(ValidationError):
            services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        services.add_attachment(alice, owner_task, upload=upload(PDF))

    def test_the_count_limit_does_not_mix_the_targets(
        self, alice: User, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> None:
        other = room_services.create_item(alice, owner_room, name="Other item")
        for _ in range(MAX_ATTACHMENTS_PER_TASK):
            services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        services.add_attachment(alice, None, home=alice_home, upload=upload(PDF))
        services.add_attachment(alice, None, item=other, upload=upload(PDF))

    def test_an_item_of_another_home_is_refused(
        self, alice: User, alice_home: Home, bob: User, bob_home: Home
    ) -> None:
        room = room_services.create_room(bob, bob_home, name="Their room")
        theirs = room_services.create_item(bob, room, name="Their boiler")
        with pytest.raises(ValidationError):
            services.add_attachment(alice, None, item=theirs, home=alice_home, upload=upload(PDF))
        with pytest.raises(PermissionDenied):
            services.add_attachment(alice, None, item=theirs, upload=upload(PDF))


class TestContent:
    """The content check of ADR 0034 holds for every target, and so do the limits."""

    def test_an_executable_named_pdf_is_refused(self, alice: User, owner_item: Item) -> None:
        with pytest.raises(ValidationError):
            services.add_attachment(
                alice, None, item=owner_item, upload=upload(b"MZ\x90\x00", "a.pdf")
            )
        assert not Attachment.objects.exists()

    def test_a_file_over_the_limit_is_refused(
        self, alice: User, owner_item: Item, settings: Any
    ) -> None:
        settings.HOUSECAIRN_PHOTO_MAX_BYTES = conf.MIN_PHOTO_MAX_BYTES
        big = PDF + b"0" * conf.MIN_PHOTO_MAX_BYTES
        with pytest.raises(ValidationError):
            services.add_attachment(alice, None, item=owner_item, upload=upload(big))

    def test_a_view_only_member_cannot_add(self, reader: User, owner_item: Item) -> None:
        with pytest.raises(PermissionDenied):
            services.add_attachment(reader, None, item=owner_item, upload=upload(PDF))


class TestItemSheet:
    def test_a_paper_is_added_from_the_sheet_and_listed_under_its_type(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        page = signed_in.get(item_page(alice_home, owner_item)).content.decode()
        assert "No paper yet." not in page
        assert url("paper-add", alice_home, item_id=owner_item.id) in page
        response = signed_in.post(
            url("paper-add", alice_home, item_id=owner_item.id),
            {"uploads": upload(PDF, "invoice.pdf"), "kind": "invoice"},
        )
        assert response.status_code == 302
        assert response["Location"] == item_page(alice_home, owner_item)
        page = signed_in.get(item_page(alice_home, owner_item)).content.decode()
        assert "invoice.pdf" in page
        assert "Invoice" in page
        assert "No paper yet." not in page

    def test_the_block_comes_before_the_history_and_is_hidden_when_empty_for_a_reader(
        self,
        client: Client,
        reader: User,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        owner_occurrence: Occurrence,
    ) -> None:
        services.complete(alice, owner_occurrence)
        client.force_login(reader)
        assert 'id="papers"' not in client.get(item_page(alice_home, owner_item)).content.decode()
        services.add_attachment(alice, None, item=owner_item, upload=upload(PDF, "manual.pdf"))
        page = client.get(item_page(alice_home, owner_item)).content.decode()
        assert "manual.pdf" in page
        assert "Delete" not in page
        assert "papers/new" not in page
        assert page.index("To do here") < page.index('id="papers"') < page.index("<h2>History")

    def test_a_view_only_member_cannot_reach_the_form_or_delete(
        self, client: Client, reader: User, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        paper = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        client.force_login(reader)
        assert client.get(url("paper-add", alice_home, item_id=owner_item.id)).status_code == 403
        assert (
            client.post(url("attachment-delete", alice_home, attachment_id=paper.id)).status_code
            == 403
        )
        assert Attachment.objects.filter(id=paper.id).exists()

    def test_a_bad_file_shows_its_error(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        response = signed_in.post(
            url("paper-add", alice_home, item_id=owner_item.id),
            {"uploads": upload(b"MZ\x90\x00", "evil.pdf")},
        )
        assert response.status_code == 200
        assert "evil.pdf" in response.content.decode()
        assert not Attachment.objects.exists()

    def test_an_oversized_body_is_refused_before_it_is_read(
        self, signed_in: Client, alice_home: Home, owner_item: Item, settings: Any
    ) -> None:
        settings.HOUSECAIRN_PHOTO_MAX_BYTES = conf.MIN_PHOTO_MAX_BYTES
        response = signed_in.post(
            url("paper-add", alice_home, item_id=owner_item.id),
            data=b"x",
            content_type="multipart/form-data; boundary=x",
            headers={"Content-Length": str(conf.MIN_PHOTO_MAX_BYTES * 6 + conf.MULTIPART_OVERHEAD)},
        )
        assert response.status_code == 413

    def test_delete_goes_back_to_the_sheet_and_erases_the_file(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        django_capture_on_commit_callbacks: Callable[..., Any],
    ) -> None:
        paper = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        path = paper.file.path
        with django_capture_on_commit_callbacks(execute=True):
            response = signed_in.post(url("attachment-delete", alice_home, attachment_id=paper.id))
        assert response["Location"] == item_page(alice_home, owner_item)
        assert not Attachment.objects.filter(id=paper.id).exists()
        assert not Path(path).exists()


class TestIsolation:
    def test_another_home_cannot_read_add_or_delete(
        self,
        client: Client,
        alice: User,
        bob: User,
        bob_home: Home,
        alice_home: Home,
        owner_item: Item,
    ) -> None:
        paper = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        client.force_login(bob)
        for home in (alice_home, bob_home):
            assert client.get(url("attachment", home, attachment_id=paper.id)).status_code == 404
            assert (
                client.post(url("attachment-delete", home, attachment_id=paper.id)).status_code
                == 404
            )
            assert (
                client.post(
                    url("paper-add", home, item_id=owner_item.id), {"uploads": upload(PDF)}
                ).status_code
                == 404
            )
        assert Attachment.objects.count() == 1


class TestProof:
    def test_the_proof_of_a_time_done_is_a_paper_of_that_time(
        self,
        signed_in: Client,
        alice_home: Home,
        alice: User,
        owner_task: Task,
        owner_occurrence: Occurrence,
    ) -> None:
        services.complete(alice, owner_occurrence)
        done = owner_task.occurrences.get(status="done")
        address = url("proof-add", alice_home, task_id=owner_task.id, occurrence_id=done.id)
        form = signed_in.get(address).content.decode()
        assert re.search(r'<option value="proof"\s+selected', form)
        response = signed_in.post(
            address, {"uploads": upload(PDF, "chimney-sweep.pdf"), "kind": "proof"}
        )
        assert response.status_code == 302
        proof = Attachment.objects.get()
        assert (proof.task_id, proof.occurrence_id, proof.kind) == (
            owner_task.id,
            done.id,
            PaperKind.PROOF,
        )
        task_page = signed_in.get(url("detail", alice_home, task_id=owner_task.id))
        assert "Proof: chimney-sweep.pdf" in task_page.content.decode()
        details = signed_in.get(
            url("occurrence-edit", alice_home, task_id=owner_task.id, occurrence_id=done.id)
        ).content.decode()
        assert "chimney-sweep.pdf" in details
        assert "Attach a proof" in details

    def test_the_details_page_offers_the_proof_folded_and_never_requires_it(
        self,
        signed_in: Client,
        alice_home: Home,
        alice: User,
        owner_task: Task,
        owner_occurrence: Occurrence,
    ) -> None:
        services.complete(alice, owner_occurrence)
        done = owner_task.occurrences.get(status="done")
        address = url("occurrence-edit", alice_home, task_id=owner_task.id, occurrence_id=done.id)
        page = signed_in.get(address).content.decode()
        assert "<details" in page
        assert '<details class="card" open' not in page
        assert signed_in.post(address, {"completed_on": "2026-06-14"}).status_code == 302

    def test_a_time_of_another_task_is_refused(
        self, signed_in: Client, alice: User, alice_home: Home, owner_task: Task
    ) -> None:
        other = services.create_task(alice, alice_home, title="other")
        occurrence = services.open_occurrence_of(other)
        assert occurrence is not None
        response = signed_in.get(
            url("proof-add", alice_home, task_id=owner_task.id, occurrence_id=occurrence.id)
        )
        assert response.status_code == 404


class TestApi:
    def test_create_list_filter_and_rename_a_paper_of_an_item(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        api_client.force_authenticate(alice)
        created = api_client.post(
            api("paper-list", alice_home),
            {"item": str(owner_item.id), "file": upload(PDF), "kind": "warranty"},
            format="multipart",
        )
        assert created.status_code == 201, created.content
        body = created.json()
        assert (body["item"], body["task"], body["kind"]) == (
            str(owner_item.id),
            None,
            "warranty",
        )
        assert body["content_url"].endswith(f"/papers/{body['id']}/content/")
        listed = api_client.get(api("paper-list", alice_home), {"item": str(owner_item.id)})
        assert [a["id"] for a in listed.json()["results"]] == [body["id"]]
        patched = api_client.patch(
            api("paper-detail", alice_home, attachment_id=body["id"]),
            {"kind": "invoice"},
            format="json",
        )
        assert patched.json()["kind"] == "invoice"
        content = api_client.get(api("paper-content", alice_home, attachment_id=body["id"]))
        assert content.status_code == 200
        assert (
            api_client.delete(api("paper-detail", alice_home, attachment_id=body["id"])).status_code
            == 204
        )

    def test_a_paper_of_the_home_and_bad_input(
        self,
        api_client: APIClient,
        alice: User,
        alice_home: Home,
        owner_task: Task,
        owner_item: Item,
    ) -> None:
        api_client.force_authenticate(alice)
        address = api("paper-list", alice_home)
        home_paper = api_client.post(address, {"file": upload(PDF)}, format="multipart")
        assert home_paper.status_code == 201
        assert (home_paper.json()["task"], home_paper.json()["item"]) == (None, None)
        for data in (
            {"task": str(owner_task.id), "item": str(owner_item.id), "file": upload(PDF)},
            {"item": str(owner_item.id), "file": upload(PDF), "kind": "contract"},
            {"item": str(owner_item.id), "file": upload(b"MZ\x90\x00", "a.pdf")},
        ):
            assert api_client.post(address, data, format="multipart").status_code == 400, data

    def test_attachments_keep_their_contract_and_never_show_other_papers(
        self,
        api_client: APIClient,
        alice: User,
        alice_home: Home,
        owner_task: Task,
        owner_item: Item,
    ) -> None:
        api_client.force_authenticate(alice)
        services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        services.add_attachment(alice, None, home=alice_home, upload=upload(PDF))
        mine = services.add_attachment(alice, owner_task, upload=upload(PDF), kind="manual")
        listed = api_client.get(api("attachment-list", alice_home)).json()["results"]
        assert [a["id"] for a in listed] == [str(mine.id)]
        assert listed[0]["task"] == str(owner_task.id)
        assert listed[0]["kind"] == "manual"
        assert "item" not in listed[0]
        everything = api_client.get(api("paper-list", alice_home)).json()["results"]
        assert len(everything) == 3
        theirs = [a for a in everything if a["id"] != str(mine.id)]
        assert (
            api_client.get(
                api("attachment-detail", alice_home, attachment_id=theirs[0]["id"])
            ).status_code
            == 404
        )

    def test_the_api_does_not_take_an_item_of_another_home(
        self, api_client: APIClient, alice: User, bob: User, alice_home: Home, bob_home: Home
    ) -> None:
        room = room_services.create_room(bob, bob_home, name="Their room")
        theirs = room_services.create_item(bob, room, name="Their boiler")
        api_client.force_authenticate(alice)
        response = api_client.post(
            api("paper-list", alice_home),
            {"item": str(theirs.id), "file": upload(PDF)},
            format="multipart",
        )
        assert response.status_code == 404
        assert not Attachment.objects.exists()

    def test_another_home_cannot_read_a_paper(
        self,
        api_client: APIClient,
        alice: User,
        bob: User,
        alice_home: Home,
        bob_home: Home,
        owner_item: Item,
    ) -> None:
        paper = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        api_client.force_authenticate(bob)
        for home in (alice_home, bob_home):
            address = api("paper-detail", home, attachment_id=paper.id)
            assert api_client.get(address).status_code in (403, 404)
            assert api_client.delete(address).status_code in (403, 404)
        assert Attachment.objects.filter(id=paper.id).exists()


class TestWayOut:
    def test_deleting_an_item_erases_its_papers_and_only_those(
        self,
        alice: User,
        owner_item: Item,
        owner_task: Task,
        django_capture_on_commit_callbacks: Callable[..., Any],
    ) -> None:
        mine = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        kept = services.add_attachment(alice, owner_task, upload=upload(PDF))
        with django_capture_on_commit_callbacks(execute=True):
            room_services.delete_item(alice, owner_item)
        assert not Attachment.objects.filter(id=mine.id).exists()
        assert Attachment.all_objects.filter(id=mine.id).exists()
        assert not Path(mine.file.path).exists()
        assert Attachment.objects.filter(id=kept.id).exists()
        assert Path(kept.file.path).read_bytes() == PDF

    def test_deleting_a_room_erases_the_papers_of_its_items(
        self,
        alice: User,
        owner_room: Room,
        owner_item: Item,
        django_capture_on_commit_callbacks: Callable[..., Any],
    ) -> None:
        paper = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF))
        with django_capture_on_commit_callbacks(execute=True):
            room_services.delete_room(alice, owner_room)
        assert not Attachment.objects.filter(id=paper.id).exists()
        assert not Path(paper.file.path).exists()

    def test_the_export_holds_the_papers_of_items_and_of_the_home(
        self, client: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        item_paper = services.add_attachment(
            alice, None, item=owner_item, upload=upload(PDF, "i.pdf"), kind="manual"
        )
        home_paper = services.add_attachment(alice, None, home=alice_home, upload=upload(PDF))
        client.force_login(alice)
        response = client.post(reverse("homes:export", kwargs={"home_id": alice_home.id}))
        streamed = b"".join(response.streaming_content)  # type: ignore[attr-defined]
        archive = zipfile.ZipFile(io.BytesIO(streamed))
        by_id = {a["id"]: a for a in export_data(archive)["attachments"]}
        assert by_id[str(item_paper.id)]["item"] == str(owner_item.id)
        assert by_id[str(item_paper.id)]["kind"] == "manual"
        assert by_id[str(item_paper.id)]["task"] is None
        assert by_id[str(home_paper.id)]["item"] is None
        assert archive.read(by_id[str(item_paper.id)]["file"]) == PDF

    def test_the_file_of_a_task_deleted_from_a_phone_is_not_exported(
        self, client: Client, alice: User, alice_home: Home, owner_task: Task
    ) -> None:
        gone = services.add_attachment(alice, owner_task, upload=upload(PDF, "gone.pdf"))
        kept = services.add_attachment(alice, None, home=alice_home, upload=upload(PDF))
        sync_rows.soft_delete(owner_task)
        assert Attachment.objects.filter(id=gone.id).exists()
        client.force_login(alice)
        response = client.post(reverse("homes:export", kwargs={"home_id": alice_home.id}))
        streamed = b"".join(response.streaming_content)  # type: ignore[attr-defined]
        archive = zipfile.ZipFile(io.BytesIO(streamed))
        ids = {a["id"] for a in export_data(archive)["attachments"]}
        assert str(gone.id) not in ids
        assert str(kept.id) in ids
        assert not [n for n in archive.namelist() if "gone" in n]

    def test_the_file_of_an_item_deleted_from_a_phone_is_not_exported(
        self, client: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        gone = services.add_attachment(alice, None, item=owner_item, upload=upload(PDF, "gone.pdf"))
        sync_rows.soft_delete(owner_item)
        assert Attachment.objects.filter(id=gone.id).exists()
        client.force_login(alice)
        response = client.post(reverse("homes:export", kwargs={"home_id": alice_home.id}))
        streamed = b"".join(response.streaming_content)  # type: ignore[attr-defined]
        archive = zipfile.ZipFile(io.BytesIO(streamed))
        ids = {a["id"] for a in export_data(archive)["attachments"]}
        assert str(gone.id) not in ids

"""Documents of Paperless-ngx kept as papers, pushed by a workflow (docs/adr/0114)."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.apitokens import services as token_services
from housecairn.audit.models import AuditEvent
from housecairn.homes import services as home_services
from housecairn.homes.models import Home, Membership, Role
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item
from housecairn.sync.models import Change
from housecairn.tasks import paperless, services
from housecairn.tasks.models import (
    MAX_ATTACHMENTS_PER_TASK,
    PaperlessConnection,
    PaperlessDocument,
)
from tests.data_support import archive_bytes, export_data
from tests.rooms_support import upload

pytest_plugins = ("tests.tasks_fixtures",)
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]

PAPERLESS = "https://paperless.example.com"


def turn_on(user: User, home: Home) -> PaperlessConnection:
    return paperless.set_connection(user, home, enabled=True, url=PAPERLESS)


def item_url(home: Home, item: Item) -> str:
    return "https://housecairn.example.com" + reverse(
        "rooms:item-detail", kwargs={"home_id": home.id, "item_id": item.id}
    )


def webhook_url(home: Home) -> str:
    return reverse("api-v1:home-paperless-webhook", kwargs={"home_id": home.id})


def bearer(api_client: APIClient, user: User, home: Home, *scopes: str) -> APIClient:
    _token, raw = token_services.issue_token(
        user, name="paperless", scopes=list(scopes), homes=[home]
    )
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return api_client


@pytest.fixture
def on(alice: User, alice_home: Home) -> PaperlessConnection:
    return turn_on(alice, alice_home)


class TestConnection:
    def test_it_is_off_by_default_and_refuses_documents(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        assert not paperless.is_on(alice_home)
        with pytest.raises(paperless.PaperlessOffError):
            paperless.receive(alice, alice_home, document=1, target=str(owner_item.id))
        assert not PaperlessDocument.objects.exists()

    def test_turning_on_needs_the_address_and_keeps_it_clean(
        self, alice: User, alice_home: Home
    ) -> None:
        with pytest.raises(ValidationError):
            paperless.set_connection(alice, alice_home, enabled=True, url="")
        connection = paperless.set_connection(
            alice, alice_home, enabled=True, url=" https://paperless.example.com/sub/?a=1#x "
        )
        assert connection.url == "https://paperless.example.com/sub"

    @pytest.mark.parametrize(
        "url", ["javascript:alert(1)", "file:///etc/passwd", "ftp://x.example"]
    )
    def test_an_address_that_is_not_a_web_page_is_refused(
        self, alice: User, alice_home: Home, url: str
    ) -> None:
        with pytest.raises(ValidationError):
            paperless.set_connection(alice, alice_home, enabled=True, url=url)
        assert not paperless.is_on(alice_home)

    def test_only_a_manager_turns_it_on(self, alice_home: Home, member: User, reader: User) -> None:
        for user in (member, reader):
            with pytest.raises(PermissionDenied):
                turn_on(user, alice_home)
        assert not PaperlessConnection.objects.exists()

    def test_turning_on_and_off_is_in_the_log_without_the_address(
        self, alice: User, alice_home: Home
    ) -> None:
        turn_on(alice, alice_home)
        turn_on(alice, alice_home)  # no change, no new entry
        paperless.set_connection(alice, alice_home, enabled=False, url=PAPERLESS)
        actions = list(
            AuditEvent.objects.filter(home_id=alice_home.id, action__startswith="paperless.")
            .order_by("created_at")
            .values_list("action", flat=True)
        )
        assert actions == ["paperless.turned_on", "paperless.turned_off"]
        assert "paperless.example.com" not in str(
            list(AuditEvent.objects.values_list("detail", flat=True))
        )

    def test_an_archived_home_cannot_turn_it_on(self, alice: User, alice_home: Home) -> None:
        home_services.archive_home(alice, alice_home)
        with pytest.raises(home_services.HomeArchivedError):
            turn_on(alice, alice_home)


@pytest.mark.usefixtures("on")
class TestReceive:
    def test_a_document_becomes_a_paper_of_the_item_with_its_link(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        received = paperless.receive(
            alice,
            alice_home,
            document=42,
            target=item_url(alice_home, owner_item),
            title="Boiler invoice",
            kind="Invoice",
        )
        paper = received.document
        assert received.created
        assert (paper.item, paper.document, paper.title, paper.kind) == (
            owner_item,
            42,
            "Boiler invoice",
            "invoice",
        )
        link = paperless.document_url(paperless.connection_of(alice_home), paper)
        assert link == "https://paperless.example.com/documents/42/details"

    @pytest.mark.parametrize(
        "target",
        [
            lambda home, item: str(home.id),
            lambda home, item: reverse("homes:detail", kwargs={"home_id": home.id}),
            lambda home, item: (
                "https://h.example.com"
                + reverse("homes:detail", kwargs={"home_id": home.id})
                + "?tab=1#papers"
            ),
        ],
    )
    def test_the_home_itself_is_a_target(
        self,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        target: Callable[[Home, Item], str],
    ) -> None:
        paper = paperless.receive(
            alice, alice_home, document=7, target=target(alice_home, owner_item)
        ).document
        assert paper.item is None

    @pytest.mark.parametrize(
        "prefix", ["/housecairn", "/api/hassio_ingress/AbCdEf0123456789", "/a/b/c/d"]
    )
    def test_an_address_under_a_prefix_finds_its_item(
        self, alice: User, alice_home: Home, owner_item: Item, prefix: str
    ) -> None:
        path = prefix + reverse(
            "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
        )
        paper = paperless.receive(alice, alice_home, document=3, target=path).document
        assert paper.item == owner_item

    def test_sent_twice_it_is_the_same_paper_and_follows_paperless(
        self, alice: User, alice_home: Home, owner_item: Item, owner_room: Any
    ) -> None:
        first = paperless.receive(
            alice, alice_home, document=5, target=str(owner_item.id), title="Scan"
        )
        again = paperless.receive(
            alice, alice_home, document=5, target=str(owner_item.id), title="Scan"
        )
        assert first.created
        assert not again.created
        assert again.document.pk == first.document.pk
        other = room_services.create_item(alice, owner_room, name="Dishwasher")
        moved = paperless.receive(
            alice, alice_home, document=5, target=str(other.id), title="Dishwasher manual"
        )
        assert not moved.created
        assert PaperlessDocument.objects.count() == 1
        paper = PaperlessDocument.objects.get()
        assert (paper.item, paper.title) == (other, "Dishwasher manual")

    @pytest.mark.parametrize(
        "target",
        [
            "",
            "   ",
            "not a link",
            "https://evil.example.com/",
            "javascript:alert(1)",
            "00000000-0000-0000-0000-000000000000",
            "/h/00000000-0000-0000-0000-000000000000/items/00000000-0000-0000-0000-000000000000/",
            "x" * (paperless.TARGET_MAX_LENGTH + 1),
            "/a" * 200,
            "/h/\u202e/",
        ],
    )
    def test_a_target_that_names_nothing_of_the_home_is_refused(
        self, alice: User, alice_home: Home, target: str
    ) -> None:
        with pytest.raises(ValidationError) as caught:
            paperless.receive(alice, alice_home, document=9, target=target)
        assert "target" in caught.value.message_dict
        assert not PaperlessDocument.objects.exists()

    def test_an_item_of_another_home_is_refused_with_the_same_message(
        self, alice: User, bob: User, alice_home: Home, bob_home: Home, owner_item: Item
    ) -> None:
        theirs = room_services.create_item(
            bob, room_services.create_room(bob, bob_home, name="Garage"), name="Car"
        )
        messages = []
        their_sheet = reverse("homes:detail", kwargs={"home_id": bob_home.id})
        for target in (str(theirs.id), item_url(bob_home, theirs), str(bob_home.id), their_sheet):
            with pytest.raises(ValidationError) as caught:
                paperless.receive(alice, alice_home, document=9, target=target)
            messages.append(caught.value.message_dict)
        with pytest.raises(ValidationError) as unknown:
            paperless.receive(
                alice, alice_home, document=9, target="00000000-0000-0000-0000-000000000000"
            )
        assert all(found == unknown.value.message_dict for found in messages)
        assert not PaperlessDocument.objects.exists()

    def test_a_deleted_item_is_not_a_target(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        room_services.delete_item(alice, owner_item)
        with pytest.raises(ValidationError):
            paperless.receive(alice, alice_home, document=1, target=str(owner_item.id))

    def test_the_title_is_cleaned_and_bounded(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        title = "Invoice\u202e\x00\x1b[31m  2024/05 <script>" + "é" * 300
        paper = paperless.receive(
            alice, alice_home, document=1, target=str(owner_item.id), title=title
        ).document
        assert "\u202e" not in paper.title
        assert "\x00" not in paper.title
        assert "\x1b" not in paper.title
        assert paper.title.startswith("Invoice[31m 2024/05 <script>")
        assert len(paper.title) == 128

    @pytest.mark.parametrize("kind", ["Facture", "invoice ", "WARRANTY", "", "<b>"])
    def test_an_unknown_type_is_left_unset_and_a_known_one_kept(
        self, alice: User, alice_home: Home, owner_item: Item, kind: str
    ) -> None:
        paper = paperless.receive(
            alice, alice_home, document=1, target=str(owner_item.id), kind=kind
        ).document
        assert paper.kind == {"invoice ": "invoice", "WARRANTY": "warranty"}.get(kind, "")

    def test_the_limit_of_papers_counts_the_documents_and_the_files(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        for number in range(1, MAX_ATTACHMENTS_PER_TASK + 1):
            paperless.receive(alice, alice_home, document=number, target=str(owner_item.id))
        with pytest.raises(ValidationError):
            paperless.receive(alice, alice_home, document=999, target=str(owner_item.id))
        with pytest.raises(ValidationError):
            services.add_attachment(
                alice,
                None,
                item=owner_item,
                upload=upload(b"%PDF-1.4\n%%EOF\n", "a.pdf", "application/pdf"),
            )
        # Sent again, one already there is no new paper and passes.
        assert not paperless.receive(
            alice, alice_home, document=1, target=str(owner_item.id), title="New"
        ).created

    def test_a_view_only_member_sends_nothing_and_a_member_does(
        self, alice_home: Home, owner_item: Item, member: User, reader: User
    ) -> None:
        with pytest.raises(PermissionDenied):
            paperless.receive(reader, alice_home, document=1, target=str(owner_item.id))
        assert paperless.receive(member, alice_home, document=1, target=str(owner_item.id))

    def test_the_papers_of_an_item_go_with_it_and_the_document_comes_back_as_new(
        self, alice: User, alice_home: Home, owner_item: Item, owner_room: Any
    ) -> None:
        paperless.receive(alice, alice_home, document=1, target=str(owner_item.id))
        room_services.delete_item(alice, owner_item)
        assert not paperless.documents_of(alice_home).exists()
        other = room_services.create_item(alice, owner_room, name="New boiler")
        assert paperless.receive(alice, alice_home, document=1, target=str(other.id)).created

    def test_a_paper_taken_away_comes_back_when_paperless_sends_it_again(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        paper = paperless.receive(alice, alice_home, document=3, target=str(owner_item.id))
        paperless.delete_document(alice, paper.document)
        assert not paperless.documents_of(alice_home).exists()
        again = paperless.receive(alice, alice_home, document=3, target=str(owner_item.id))
        assert again.created
        assert paperless.documents_of(alice_home).count() == 1

    def test_nothing_reaches_the_change_feed_of_the_phones(
        self, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        before = Change.objects.count()
        paper = paperless.receive(alice, alice_home, document=1, target=str(owner_item.id))
        paperless.delete_document(alice, paper.document)
        assert Change.objects.count() == before


class TestApi:
    def body(self, item: Item, home: Home, **extra: Any) -> dict[str, Any]:
        return {"document": "42", "title": "Invoice", "target": item_url(home, item), **extra}

    def test_off_answers_its_code(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        response = api_client.post(
            webhook_url(alice_home), self.body(owner_item, alice_home), format="json"
        )
        assert response.status_code == 403
        assert response.json()["code"] == "paperless_off"

    @pytest.mark.usefixtures("on")
    def test_an_events_token_sends_and_reads_nothing(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        url = webhook_url(alice_home)
        first = api_client.post(url, self.body(owner_item, alice_home), format="json")
        assert first.status_code == 201
        assert set(first.json()) == {"id", "document", "created"}
        again = api_client.post(url, self.body(owner_item, alice_home), format="json")
        assert again.status_code == 200
        assert again.json()["id"] == first.json()["id"]
        assert again.json()["created"] is False
        listed = reverse("api-v1:home-paperless-document-list", kwargs={"home_id": alice_home.id})
        assert api_client.get(listed).status_code == 403
        settings_url = reverse("api-v1:home-paperless", kwargs={"home_id": alice_home.id})
        assert api_client.get(settings_url).status_code == 403

    @pytest.mark.usefixtures("on")
    def test_paperless_may_send_a_form(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        response = api_client.post(
            webhook_url(alice_home), self.body(owner_item, alice_home), format=None
        )
        assert response.status_code == 201

    @pytest.mark.usefixtures("on")
    def test_a_file_is_never_taken(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        body = {
            **self.body(owner_item, alice_home),
            "file": upload(b"%PDF-1.4\n", "a.pdf", "application/pdf"),
        }
        response = api_client.post(webhook_url(alice_home), body, format="multipart")
        assert response.status_code == 415
        assert not PaperlessDocument.objects.exists()

    @pytest.mark.parametrize("scope", ["read", "write"])
    @pytest.mark.usefixtures("on")
    def test_only_an_events_token_sends(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item, scope: str
    ) -> None:
        bearer(api_client, alice, alice_home, scope)
        response = api_client.post(
            webhook_url(alice_home), self.body(owner_item, alice_home), format="json"
        )
        assert response.status_code == 403
        assert not PaperlessDocument.objects.exists()

    @pytest.mark.parametrize(
        "document",
        ["0", "-1", "2147483648", "1.5", "1e3", "abc", "", True, None, [1], {"a": 1}],
    )
    @pytest.mark.usefixtures("on")
    def test_a_number_out_of_range_is_refused(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item, document: Any
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        body = self.body(owner_item, alice_home, document=document)
        response = api_client.post(webhook_url(alice_home), body, format="json")
        assert response.status_code == 400
        assert not PaperlessDocument.objects.exists()

    @pytest.mark.usefixtures("on")
    def test_a_target_of_nothing_is_a_400_without_a_paper(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        for target in ("", "https://example.com/", None):
            body = self.body(owner_item, alice_home, target=target)
            response = api_client.post(webhook_url(alice_home), body, format="json")
            assert response.status_code == 400
        assert not PaperlessDocument.objects.exists()

    @pytest.mark.usefixtures("on")
    def test_malformed_json_is_a_400(
        self, api_client: APIClient, alice: User, alice_home: Home
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        response = api_client.post(
            webhook_url(alice_home),
            '{"document": "1", "title": "a "b""}',
            content_type="application/json",
        )
        assert response.status_code == 400

    @pytest.mark.usefixtures("on")
    def test_the_home_of_someone_else_does_not_exist_for_the_token(
        self,
        api_client: APIClient,
        alice: User,
        bob: User,
        alice_home: Home,
        bob_home: Home,
        owner_item: Item,
    ) -> None:
        turn_on(bob, bob_home)
        bearer(api_client, alice, alice_home, "events")
        body = {"document": "1", "target": str(bob_home.id)}
        assert api_client.post(webhook_url(bob_home), body, format="json").status_code == 404
        assert not PaperlessDocument.objects.exists()

    @pytest.mark.usefixtures("on")
    def test_a_token_of_a_view_only_member_sends_nothing(
        self, api_client: APIClient, alice_home: Home, owner_item: Item, reader: User
    ) -> None:
        bearer(api_client, reader, alice_home, "events")
        response = api_client.post(
            webhook_url(alice_home), self.body(owner_item, alice_home), format="json"
        )
        assert response.status_code == 403

    @pytest.mark.usefixtures("on")
    def test_an_archived_home_takes_no_document(
        self, api_client: APIClient, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        bearer(api_client, alice, alice_home, "events")
        home_services.archive_home(alice, alice_home)
        response = api_client.post(
            webhook_url(alice_home), self.body(owner_item, alice_home), format="json"
        )
        assert response.status_code == 403
        assert response.json()["code"] == "home_archived"

    def test_the_setting_is_changed_by_a_manager_signed_in_never_a_token(
        self,
        api_client: APIClient,
        alice: User,
        alice_home: Home,
        member: User,
    ) -> None:
        url = reverse("api-v1:home-paperless", kwargs={"home_id": alice_home.id})
        body = {"enabled": True, "url": PAPERLESS}
        bearer(api_client, alice, alice_home, "read", "write")
        assert api_client.get(url).json()["enabled"] is False
        assert api_client.put(url, body, format="json").status_code == 403
        api_client.credentials()
        api_client.force_authenticate(member)
        assert api_client.put(url, body, format="json").status_code == 403
        api_client.force_authenticate(alice)
        response = api_client.put(url, body, format="json")
        assert response.status_code == 200
        assert response.json()["enabled"] is True
        assert response.json()["webhook"].endswith(webhook_url(alice_home))
        off = api_client.patch(url, {"enabled": False}, format="json")
        assert (off.json()["enabled"], off.json()["url"]) == (False, PAPERLESS)
        assert api_client.patch(url, {"url": ""}, format="json").status_code == 200
        refused = api_client.patch(url, {"enabled": True}, format="json")
        assert refused.status_code == 400

    @pytest.mark.usefixtures("on")
    def test_the_papers_are_listed_and_taken_away_by_who_may_write(
        self,
        api_client: APIClient,
        alice: User,
        alice_home: Home,
        owner_item: Item,
        reader: User,
    ) -> None:
        paper = paperless.receive(
            alice, alice_home, document=4, target=str(owner_item.id), title="Manual"
        ).document
        paperless.receive(alice, alice_home, document=5, target=str(alice_home.id))
        listed = reverse("api-v1:home-paperless-document-list", kwargs={"home_id": alice_home.id})
        detail = reverse(
            "api-v1:home-paperless-document-detail",
            kwargs={"home_id": alice_home.id, "document_id": paper.id},
        )
        api_client.force_authenticate(reader)
        rows = api_client.get(listed, {"item": str(owner_item.id)}).json()["results"]
        assert [row["link"] for row in rows] == [
            "https://paperless.example.com/documents/4/details"
        ]
        assert [
            r["document"] for r in api_client.get(listed, {"home": "true"}).json()["results"]
        ] == [5]
        assert api_client.delete(detail).status_code == 403
        api_client.force_authenticate(alice)
        assert api_client.delete(detail).status_code == 204
        assert api_client.get(detail).status_code == 404

    def test_a_paper_of_another_home_is_not_found(
        self, api_client: APIClient, alice: User, bob: User, alice_home: Home, bob_home: Home
    ) -> None:
        turn_on(bob, bob_home)
        theirs = paperless.receive(bob, bob_home, document=1, target=str(bob_home.id)).document
        api_client.force_authenticate(alice)
        detail = reverse(
            "api-v1:home-paperless-document-detail",
            kwargs={"home_id": alice_home.id, "document_id": theirs.id},
        )
        assert api_client.get(detail).status_code == 404
        assert api_client.delete(detail).status_code == 404
        assert PaperlessDocument.objects.filter(pk=theirs.pk).exists()


class TestScreens:
    def settings_url(self, home: Home) -> str:
        return reverse("tasks:paperless", kwargs={"home_id": home.id})

    def test_nothing_of_paperless_shows_while_it_was_never_on(
        self, signed_in: Client, alice_home: Home, owner_item: Item
    ) -> None:
        for url in (
            reverse(
                "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
            ),
            reverse("homes:detail", kwargs={"home_id": alice_home.id}),
        ):
            assert "Paperless" not in signed_in.get(url).content.decode()
        page = signed_in.get(self.settings_url(alice_home)).content.decode()
        assert "Receive documents from Paperless-ngx" in page
        assert "Webhook address" not in page

    def test_turned_off_after_use_the_papers_stay_and_nothing_new_comes_in(
        self,
        signed_in: Client,
        api_client: APIClient,
        alice: User,
        alice_home: Home,
        owner_item: Item,
    ) -> None:
        turn_on(alice, alice_home)
        paperless.receive(
            alice, alice_home, document=5, target=str(owner_item.id), title="Boiler warranty"
        )
        paperless.set_connection(alice, alice_home, enabled=False, url=PAPERLESS)
        sheet = reverse(
            "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
        )
        assert "Boiler warranty" in signed_in.get(sheet).content.decode()
        bearer(api_client, alice, alice_home, "events")
        response = api_client.post(
            webhook_url(alice_home),
            {"document": "6", "title": "Manual", "target": str(owner_item.id)},
            format="json",
        )
        assert response.status_code == 403
        assert response.json()["code"] == "paperless_off"
        documents = paperless.documents_of(alice_home).values_list("document", flat=True)
        assert list(documents) == [5]

    def test_a_manager_turns_it_on_and_sees_what_to_set(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        url = self.settings_url(alice_home)
        response = signed_in.post(url, {"enabled": "on", "url": PAPERLESS})
        assert response.status_code == 302
        assert paperless.is_on(alice_home)
        page = signed_in.get(url).content.decode()
        assert webhook_url(alice_home) in page
        assert "get_cf_value" in page

    def test_turning_on_without_the_address_says_so(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        response = signed_in.post(self.settings_url(alice_home), {"enabled": "on", "url": ""})
        assert response.status_code == 200
        assert "Give the address of Paperless-ngx to turn it on." in response.content.decode()
        assert not paperless.is_on(alice_home)

    def test_a_member_sees_the_state_and_changes_nothing(
        self, client: Client, alice: User, alice_home: Home, member: User
    ) -> None:
        turn_on(alice, alice_home)
        client.force_login(member)
        url = self.settings_url(alice_home)
        page = client.get(url).content.decode()
        assert "On: documents from Paperless-ngx arrive as papers." in page
        assert 'name="enabled"' not in page
        assert webhook_url(alice_home) not in page
        assert client.post(url, {"enabled": "", "url": ""}).status_code == 403
        assert paperless.is_on(alice_home)

    def test_the_settings_of_another_home_are_not_found(
        self, signed_in: Client, bob_home: Home
    ) -> None:
        assert signed_in.get(self.settings_url(bob_home)).status_code == 404

    def test_a_document_shows_in_the_papers_and_is_taken_away(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        turn_on(alice, alice_home)
        paper = paperless.receive(
            alice, alice_home, document=8, target=str(owner_item.id), title="Boiler manual"
        ).document
        sheet = reverse(
            "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
        )
        page = signed_in.get(sheet).content.decode()
        assert "Boiler manual" in page
        assert 'href="https://paperless.example.com/documents/8/details"' in page
        assert 'rel="noopener noreferrer nofollow"' in page
        delete = reverse(
            "tasks:paperless-document-delete",
            kwargs={"home_id": alice_home.id, "document_id": paper.id},
        )
        assert signed_in.post(delete).status_code == 302
        assert not paperless.documents_of(alice_home).exists()
        assert "Boiler manual" not in signed_in.get(sheet).content.decode()

    def test_a_reader_sees_the_paper_of_the_home_without_taking_it_away(
        self, client: Client, alice: User, alice_home: Home, reader: User
    ) -> None:
        turn_on(alice, alice_home)
        paper = paperless.receive(
            alice, alice_home, document=9, target=str(alice_home.id), title="Deed"
        ).document
        client.force_login(reader)
        page = client.get(reverse("homes:detail", kwargs={"home_id": alice_home.id}))
        assert "Deed" in page.content.decode()
        assert "Take away" not in page.content.decode()
        delete = reverse(
            "tasks:paperless-document-delete",
            kwargs={"home_id": alice_home.id, "document_id": paper.id},
        )
        assert client.post(delete).status_code == 403
        assert paperless.documents_of(alice_home).exists()

    def test_a_paper_without_title_nor_address_still_reads(
        self, signed_in: Client, alice: User, alice_home: Home, owner_item: Item
    ) -> None:
        turn_on(alice, alice_home)
        paperless.receive(alice, alice_home, document=77, target=str(owner_item.id))
        PaperlessConnection.objects.update(url="", enabled=False)
        sheet = reverse(
            "rooms:item-detail", kwargs={"home_id": alice_home.id, "item_id": owner_item.id}
        )
        page = signed_in.get(sheet).content.decode()
        assert "Document 77" in page
        assert "/documents/77/details" not in page

    def test_advanced_settings_link_to_it(self, signed_in: Client, alice_home: Home) -> None:
        page = signed_in.get(reverse("more-advanced")).content.decode()
        assert self.settings_url(alice_home) in page


def test_the_export_holds_the_connection_and_the_numbers_only(
    alice: User, alice_home: Home, owner_item: Item
) -> None:
    turn_on(alice, alice_home)
    paperless.receive(alice, alice_home, document=3, target=str(owner_item.id), title="Invoice")
    data = export_data(archive_bytes(alice_home))
    assert [row["url"] for row in data["paperless_connections"]] == [PAPERLESS]
    rows = data["paperless_documents"]
    assert [(row["document"], row["title"], row["item"]) for row in rows] == [
        (3, "Invoice", str(owner_item.id))
    ]


def _membership(home: Home, user: User) -> Membership:
    return Membership.objects.get(home=home, user=user)


def test_a_member_made_view_only_stops_sending(
    alice: User, alice_home: Home, owner_item: Item, member: User
) -> None:
    turn_on(alice, alice_home)
    assert paperless.receive(member, alice_home, document=1, target=str(owner_item.id))
    found = _membership(alice_home, member)
    found.role = Role.READ_ONLY
    found.save()
    with pytest.raises(PermissionDenied):
        paperless.receive(member, alice_home, document=2, target=str(owner_item.id))

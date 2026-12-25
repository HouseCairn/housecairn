"""The audit log: sensitive operations recorded, seen by the right people only (docs/adr/0023)."""

from collections.abc import Callable

import pytest
from allauth.account.models import EmailAddress
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.audit import services as audit
from housecairn.audit.models import AuditEvent
from housecairn.homes import services
from housecairn.homes.models import Home, Membership, Role

pytestmark = pytest.mark.django_db

NO_DELIVERY = services.Delivery()


def actions(home: Home) -> list[str]:
    return list(
        AuditEvent.objects.filter(home_id=home.id)
        .order_by("created_at", "id")
        .values_list("action", flat=True)
    )


class TestRecording:
    def test_operations_of_a_home_are_recorded(
        self, alice: User, bob: User, alice_home: Home, add_member: Callable[..., Membership]
    ) -> None:
        membership = add_member(alice_home, bob, Role.MEMBER)
        services.change_role(alice, membership, Role.READ_ONLY)
        services.set_required_provider(
            alice, alice_home, "", declared=[], signed_in_with=frozenset()
        )
        services.invite(
            alice, alice_home, email="new@example.com", role="member", delivery=NO_DELIVERY
        )
        invitation = alice_home.invitations.get()
        services.resend_invitation(alice, invitation, delivery=NO_DELIVERY)
        services.revoke_invitation(alice, invitation)
        services.transfer_ownership(alice, alice_home, membership)
        services.leave_home(alice, alice_home)
        assert actions(alice_home) == [
            "home.created",
            "member.role_changed",
            "sso.lifted",
            "invitation.sent",
            "invitation.resent",
            "invitation.revoked",
            "ownership.transferred",
            "member.left",
        ]
        changed = AuditEvent.objects.get(action="member.role_changed")
        assert changed.detail == {"role": "read_only", "previous_role": "member"}
        assert changed.actor == alice
        assert changed.target_user == bob

    def test_an_accepted_invitation_and_a_removal(
        self, alice: User, bob: User, alice_home: Home, make_user: Callable[..., User]
    ) -> None:
        _inv, raw = services.invite(
            alice, alice_home, email="carol@example.com", role="read_only", delivery=NO_DELIVERY
        )
        carol = make_user("carol@example.com")
        # A handed-over link needs the address verified by the account (docs/adr/0020).
        EmailAddress.objects.create(user=carol, email=carol.email, primary=True, verified=True)
        services.accept_invitation(carol, raw or "")
        membership = Membership.objects.get(home=alice_home, user=carol)
        services.remove_member(alice, membership)
        assert actions(alice_home)[-2:] == ["invitation.accepted", "member.removed"]

    def test_an_entry_carries_no_content(self, alice: User, alice_home: Home) -> None:
        with pytest.raises(ValueError, match="may not carry"):
            audit.record("home.created", actor=alice, home_id=alice_home.id, name="Villa Secrète")
        with pytest.raises(ValueError, match="may not carry"):
            audit.record("home.created", actor=alice, home_id=alice_home.id, email="x@example.com")

    def test_a_home_entry_needs_its_home_and_an_instance_entry_none(self) -> None:
        from django.db import IntegrityError, transaction

        with pytest.raises(IntegrityError), transaction.atomic():
            AuditEvent.objects.create(scope="home", action="x")
        with pytest.raises(IntegrityError), transaction.atomic():
            AuditEvent.objects.create(
                scope="instance", action="x", home_id="00000000-0000-0000-0000-000000000001"
            )

    def test_the_entries_do_not_keep_the_person_after_erasure(
        self, alice: User, alice_home: Home
    ) -> None:
        alice_home_id = alice_home.id
        services.erase_home(alice_home)
        assert not AuditEvent.objects.filter(home_id=alice_home_id).exists()


class TestVisibility:
    def test_only_owners_read_their_homes_log(
        self,
        client: Client,
        alice: User,
        bob: User,
        alice_home: Home,
        bob_home: Home,
        add_member: Callable[..., Membership],
        make_user: Callable[..., User],
    ) -> None:
        carol = make_user("carol@example.com")
        add_member(alice_home, carol, Role.MEMBER)
        url = reverse("homes:audit", kwargs={"home_id": alice_home.id})
        client.force_login(alice)
        page = client.get(url)
        assert page.status_code == 200
        assert "Home created" in page.text
        client.force_login(carol)
        assert client.get(url).status_code == 403
        client.force_login(bob)
        assert client.get(url).status_code == 404
        # Bob's own log never shows Alice's entries.
        own = client.get(reverse("homes:audit", kwargs={"home_id": bob_home.id}))
        assert "alice@example.com" not in own.text

    def test_the_log_of_the_instance_holds_no_home_entry(
        self, client: Client, alice: User, alice_home: Home, make_user: Callable[..., User]
    ) -> None:
        admin = make_user("admin@example.com", is_staff=True, is_superuser=True)
        audit.record("account.created", actor=admin, by="administrator")
        assert AuditEvent.objects.filter(scope="home").exists()
        client.force_login(admin)
        page = client.get(reverse("instance:audit"))
        assert "Account created" in page.text
        assert "Home created" not in page.text
        assert alice.email not in page.text
        assert {e.scope for e in audit.instance_log(admin)} == {"instance"}

    def test_api_is_for_owners_and_never_for_tokens(
        self, client: Client, api_client: APIClient, alice: User, bob: User, alice_home: Home
    ) -> None:
        from housecairn.apitokens import services as tokens

        url = reverse("api-v1:home-audit", kwargs={"home_id": alice_home.id})
        client.force_login(alice)
        body = client.get(url).json()
        assert [e["action"] for e in body["results"]] == ["home.created"]
        assert body["results"][0]["label"] == "Home created"
        client.force_login(bob)
        assert client.get(url).status_code == 404
        _token, raw = tokens.issue_token(
            alice, name="all", scopes=["read", "write"], homes=[alice_home]
        )
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
        assert api_client.get(url).status_code == 403

    def test_the_audit_service_refuses_non_owners(
        self, alice_home: Home, bob: User, alice: User
    ) -> None:
        from django.core.exceptions import PermissionDenied

        with pytest.raises(PermissionDenied):
            audit.home_log(bob, alice_home.id)
        with pytest.raises(PermissionDenied):
            audit.instance_log(alice)
        assert audit.home_log(alice, alice_home.id).count() == 1


class TestNames:
    """The log names people, as every other page does, and not by their address (ADR 0045)."""

    def test_the_log_of_a_home_shows_the_name(
        self,
        client: Client,
        alice: User,
        bob: User,
        alice_home: Home,
        add_member: Callable[..., Membership],
    ) -> None:
        alice.display_name = "Ally"
        alice.save()
        membership = add_member(alice_home, bob, Role.MEMBER)
        services.change_role(alice, membership, Role.READ_ONLY)
        client.force_login(alice)
        page = client.get(reverse("homes:audit", kwargs={"home_id": alice_home.id})).text
        assert "Ally" in page
        assert "bob" in page  # no display name: the start of the address, as elsewhere
        assert "alice@example.com" not in page
        assert "bob@example.com" not in page

    def test_the_log_of_the_instance_shows_the_name(
        self, client: Client, make_user: Callable[..., User]
    ) -> None:
        admin = make_user("admin@example.com", is_staff=True, is_superuser=True)
        admin.display_name = "The admin"
        admin.save()
        audit.record("account.created", actor=admin, by="administrator")
        client.force_login(admin)
        page = client.get(reverse("instance:audit")).text
        assert "The admin" in page
        assert "admin@example.com" not in page

    def test_the_api_carries_the_name(
        self,
        client: Client,
        alice: User,
        bob: User,
        alice_home: Home,
        add_member: Callable[..., Membership],
    ) -> None:
        alice.display_name = "Ally"
        alice.save()
        services.change_role(alice, add_member(alice_home, bob, Role.MEMBER), Role.READ_ONLY)
        client.force_login(alice)
        url = reverse("api-v1:home-audit", kwargs={"home_id": alice_home.id})
        entries = {e["action"]: e for e in client.get(url).json()["results"]}
        changed = entries["member.role_changed"]
        assert (changed["actor_name"], changed["target_name"]) == ("Ally", "bob")
        assert entries["home.created"]["target_name"] == ""


def test_an_unknown_action_is_shown_as_its_code() -> None:
    from housecairn.audit.labels import label

    assert label("something.new", {}) == "something.new"
    assert label("member.role_changed", {"role": "owner"}) == "Role changed to Manager"
    assert label("member.role_changed", {}) == "Role changed to"


class TestSameNameInTheLog:
    """Two people who look the same on screen show their address, as in the other lists."""

    @pytest.fixture
    def twins(
        self,
        alice: User,
        bob: User,
        alice_home: Home,
        add_member: Callable[..., Membership],
    ) -> Membership:
        membership = add_member(alice_home, bob, Role.MEMBER)
        User.objects.filter(pk=alice.pk).update(display_name="Sam")
        User.objects.filter(pk=bob.pk).update(display_name="sam\u3164")  # nothing shows
        services.change_role(alice, membership, Role.READ_ONLY)
        return membership

    def test_the_web_log_tells_them_apart(
        self, client: Client, alice: User, bob: User, alice_home: Home, twins: Membership
    ) -> None:
        client.force_login(alice)
        text = client.get(reverse("homes:audit", kwargs={"home_id": alice_home.id})).text
        assert f"Sam ({alice.email}) → sam ({bob.email})" in text

    def test_the_api_tells_them_apart(
        self, api_client: APIClient, alice: User, bob: User, alice_home: Home, twins: Membership
    ) -> None:
        api_client.force_authenticate(alice)
        url = reverse("api-v1:home-audit", kwargs={"home_id": alice_home.id})
        entries = api_client.get(url).json()["results"]
        changed = next(e for e in entries if e["action"] == "member.role_changed")
        assert changed["actor_name"] == f"Sam ({alice.email})"
        assert changed["target_name"] == f"sam ({bob.email})"

    def test_a_name_alone_in_the_log_shows_no_address(
        self, api_client: APIClient, alice: User, bob: User, alice_home: Home, twins: Membership
    ) -> None:
        User.objects.filter(pk=bob.pk).update(display_name="Bobby")
        api_client.force_authenticate(alice)
        url = reverse("api-v1:home-audit", kwargs={"home_id": alice_home.id})
        entries = api_client.get(url).json()["results"]
        changed = next(e for e in entries if e["action"] == "member.role_changed")
        assert (changed["actor_name"], changed["target_name"]) == ("Sam", "Bobby")

    def test_the_instance_log_tells_them_apart(
        self,
        client: Client,
        api_client: APIClient,
        make_user: Callable[..., User],
        alice: User,
        bob: User,
    ) -> None:
        admin = make_user("admin@example.com", is_staff=True, is_superuser=True)
        User.objects.filter(pk=alice.pk).update(display_name="Sam")
        User.objects.filter(pk=bob.pk).update(display_name="\u3164SAM")
        audit.record("account.created", actor=alice, target=bob)
        client.force_login(admin)
        text = client.get(reverse("instance:audit")).text
        assert f"Sam ({alice.email}) → SAM ({bob.email})" in text
        api_client.force_authenticate(admin)
        entries = api_client.get(reverse("api-v1:instance-audit-list")).json()["results"]
        assert (entries[0]["actor_name"], entries[0]["target_name"]) == (
            f"Sam ({alice.email})",
            f"SAM ({bob.email})",
        )

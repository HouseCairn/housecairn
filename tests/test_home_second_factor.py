"""A home that requires a second factor of its members (docs/adr/0098, ASVS 5.0 V6.3.3).

The rule follows the sign-in provider a home may require (docs/adr/0021): the same checks
refuse the home, on the web, by the API, to its tokens, its phone connections, its calendar
feed and its export. A second factor is an authenticator app or a passkey; recovery codes
alone are none.
"""

import json
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.apitokens import services as token_services
from housecairn.audit.models import AuditEvent
from housecairn.calendar import feeds
from housecairn.homes import services
from housecairn.homes.models import Home, Membership, Role
from housecairn.homes.sso import SignIn
from tests.oauth_support import connect

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


def with_totp(user: User) -> Authenticator:
    return TOTP.activate(user, generate_totp_secret()).instance


def with_passkey(user: User) -> Authenticator:
    created: Authenticator = Authenticator.objects.create(
        user=user, type=Authenticator.Type.WEBAUTHN, data={}
    )
    return created


def with_recovery_codes(user: User) -> Authenticator:
    created: Authenticator = Authenticator.objects.create(
        user=user, type=Authenticator.Type.RECOVERY_CODES, data={"seed": "x", "used_mask": 0}
    )
    return created


@pytest.fixture
def guarded_home(alice: User, alice_home: Home) -> Home:
    """Alice's home, which requires a second factor; Alice has an authenticator app."""
    with_totp(alice)
    alice_home.requires_second_factor = True
    alice_home.save()
    return alice_home


@pytest.fixture
def bob_member(
    bob: User, guarded_home: Home, add_member: Callable[[Home, User, Role], Membership]
) -> User:
    add_member(guarded_home, bob, Role.MEMBER)
    return bob


def signed_in(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


def bearer(raw: str) -> APIClient:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return client


class TestOpening:
    def test_a_member_without_a_second_factor_is_sent_to_add_one(
        self, bob_member: User, guarded_home: Home
    ) -> None:
        client = signed_in(bob_member)
        page = client.get(reverse("homes:detail", kwargs={"home_id": guarded_home.id}))
        assert page.status_code == 302
        assert page["Location"] == reverse("mfa_index")
        landed = client.get(page["Location"])
        assert "opens only for accounts with a second factor" in landed.text

    def test_the_reason_is_in_french_too(self, bob_member: User, guarded_home: Home) -> None:
        client = signed_in(bob_member)
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "fr"
        page = client.get(
            reverse("homes:detail", kwargs={"home_id": guarded_home.id}),
            HTTP_ACCEPT_LANGUAGE="fr",
            follow=True,
        )
        assert "second facteur" in page.text

    def test_an_action_is_refused_with_the_way_to_add_one(
        self, bob_member: User, guarded_home: Home
    ) -> None:
        client = signed_in(bob_member)
        response = client.post(
            reverse("homes:invite", kwargs={"home_id": guarded_home.id}),
            {"email": "x@example.com", "role": "member"},
        )
        assert response.status_code == 403
        assert reverse("mfa_index") in response.text
        assert not guarded_home.invitations.exists()

    @pytest.mark.parametrize("make_factor", [with_totp, with_passkey])
    def test_an_app_or_a_passkey_opens_the_home(
        self, bob_member: User, guarded_home: Home, make_factor: Callable[[User], Any]
    ) -> None:
        make_factor(bob_member)
        page = signed_in(bob_member).get(
            reverse("homes:detail", kwargs={"home_id": guarded_home.id})
        )
        assert page.status_code == 200

    def test_recovery_codes_alone_do_not_open_it(
        self, bob_member: User, guarded_home: Home
    ) -> None:
        with_recovery_codes(bob_member)
        page = signed_in(bob_member).get(
            reverse("homes:detail", kwargs={"home_id": guarded_home.id})
        )
        assert page.status_code == 302

    def test_a_reader_is_held_to_it_as_well(
        self,
        make_user: Callable[..., User],
        guarded_home: Home,
        add_member: Callable[[Home, User, Role], Membership],
    ) -> None:
        carol = make_user("carol@example.com")
        add_member(guarded_home, carol, Role.READ_ONLY)
        page = signed_in(carol).get(reverse("homes:detail", kwargs={"home_id": guarded_home.id}))
        assert page.status_code == 302

    def test_the_list_shows_the_home_locked(self, bob_member: User, guarded_home: Home) -> None:
        html = signed_in(bob_member).get(reverse("homes:list")).text
        assert guarded_home.name in html
        assert "Second factor required" in html

    def test_leaving_the_home_stays_possible(self, bob_member: User, guarded_home: Home) -> None:
        client = signed_in(bob_member)
        page = client.get(reverse("homes:leave", kwargs={"home_id": guarded_home.id}))
        assert page.status_code == 200
        client.post(reverse("homes:leave", kwargs={"home_id": guarded_home.id}))
        assert not Membership.objects.filter(home=guarded_home, user=bob_member).exists()


class TestIsolation:
    def test_the_other_homes_and_the_account_stay_open(
        self, bob_member: User, bob_home: Home, guarded_home: Home
    ) -> None:
        client = signed_in(bob_member)
        assert (
            client.get(reverse("homes:detail", kwargs={"home_id": bob_home.id})).status_code == 200
        )
        assert client.get(reverse("profile")).status_code == 200
        assert client.get(reverse("mfa_index")).status_code == 200

    def test_a_member_of_another_home_is_not_touched(
        self, bob: User, bob_home: Home, guarded_home: Home
    ) -> None:
        page = signed_in(bob).get(reverse("homes:detail", kwargs={"home_id": bob_home.id}))
        assert page.status_code == 200
        # And the guarded home stays unknown to him, as before: 404, not the rule.
        other = signed_in(bob).get(reverse("homes:detail", kwargs={"home_id": guarded_home.id}))
        assert other.status_code == 404

    def test_only_the_home_with_the_rule_needs_a_factor(
        self, bob_home: Home, guarded_home: Home
    ) -> None:
        assert services.is_open(bob_home, SignIn(second_factor=False))
        assert services.is_open(bob_home, frozenset())
        assert not services.is_open(guarded_home, SignIn(second_factor=False))
        assert not services.is_open(guarded_home, frozenset())
        assert services.is_open(guarded_home, SignIn(second_factor=True))


class TestApi:
    def test_the_session_gets_a_coded_refusal(self, bob_member: User, guarded_home: Home) -> None:
        client = APIClient()
        client.force_authenticate(bob_member)
        client.force_login(bob_member)
        url = reverse("api-v1:home-detail", kwargs={"home_id": guarded_home.id})
        answer = client.get(url)
        assert answer.status_code == 403
        assert answer.json()["code"] == "second_factor_required"
        listed = client.get(reverse("api-v1:home-list")).json()
        rows = listed["results"] if isinstance(listed, dict) else listed
        (row,) = [r for r in rows if r["id"] == str(guarded_home.id)]
        assert row["locked"] is True
        assert row["requires_second_factor"] is True

    def test_a_token_of_a_member_without_a_factor_is_refused(
        self, bob_member: User, guarded_home: Home
    ) -> None:
        with_totp(bob_member)
        _token, raw = token_services.issue_token(
            bob_member, name="script", scopes=["read"], homes=[guarded_home]
        )
        url = reverse("api-v1:home-detail", kwargs={"home_id": guarded_home.id})
        assert bearer(raw).get(url).status_code == 200
        Authenticator.objects.filter(user=bob_member).delete()
        answer = bearer(raw).get(url)
        assert answer.status_code == 403
        assert answer.json()["code"] == "second_factor_required"

    def test_no_token_is_made_for_it_without_a_factor(
        self, bob_member: User, guarded_home: Home
    ) -> None:
        with pytest.raises(services.SecondFactorRequiredError):
            token_services.create_token(
                bob_member,
                name="script",
                scopes=["read"],
                homes=[guarded_home],
                lifetime_days=token_services.default_lifetime_days(),
                signed_in_with=SignIn(second_factor=False),
            )

    def test_the_token_form_says_why(self, bob_member: User, guarded_home: Home) -> None:
        page = signed_in(bob_member).post(
            reverse("api-tokens:new"),
            {
                "name": "Home Assistant",
                "scopes": ["read"],
                "homes": [str(guarded_home.id)],
                "lifetime_days": "90",
            },
        )
        assert "opens only for accounts with a second factor" in page.text

    def test_the_phone_connection_is_refused(self, bob_member: User, guarded_home: Home) -> None:
        with_totp(bob_member)
        phone = connect(bob_member, [guarded_home])
        Authenticator.objects.filter(user=bob_member).delete()
        headers = {"HTTP_AUTHORIZATION": f"Bearer {phone.access}"}
        homes = Client().get("/api/v1/sync/homes/", secure=True, **headers)
        assert homes.json()["homes"] == []
        answer = Client().get(
            f"/api/v1/sync/homes/{guarded_home.id}/changes", secure=True, **headers
        )
        assert answer.status_code == 403
        assert answer.json()["code"] == "second_factor_required"

    def test_an_owner_signed_in_sets_it_by_the_api(self, alice: User, alice_home: Home) -> None:
        client = APIClient()
        client.force_login(alice)
        url = reverse("api-v1:home-detail", kwargs={"home_id": alice_home.id})
        body = json.dumps({"requires_second_factor": True})
        refused = client.patch(url, body, content_type="application/json")
        assert refused.status_code == 400
        with_totp(alice)
        answer = client.patch(url, body, content_type="application/json")
        assert answer.status_code == 200
        assert answer.json()["requires_second_factor"] is True

    def test_a_token_cannot_change_it(self, alice: User, guarded_home: Home) -> None:
        _token, raw = token_services.issue_token(
            alice, name="script", scopes=["read", "write"], homes=[guarded_home]
        )
        url = reverse("api-v1:home-detail", kwargs={"home_id": guarded_home.id})
        body = json.dumps({"requires_second_factor": False})
        answer = bearer(raw).patch(url, body, content_type="application/json")
        assert answer.status_code == 403
        guarded_home.refresh_from_db()
        assert guarded_home.requires_second_factor is True


class TestFeedAndExport:
    def test_the_calendar_feed_leaves_the_home_out(self, alice: User, guarded_home: Home) -> None:
        assert guarded_home not in feeds.feed_homes(alice)

    def test_the_export_is_refused(self, bob_member: User, guarded_home: Home) -> None:
        client = APIClient()
        client.force_login(bob_member)
        url = reverse("api-v1:home-export", kwargs={"home_id": guarded_home.id})
        answer = client.post(url)
        assert answer.status_code == 403
        assert answer.json()["code"] == "second_factor_required"


class TestSettingTheRule:
    def url(self, home: Home) -> str:
        return reverse("homes:required-second-factor", kwargs={"home_id": home.id})

    def test_an_owner_with_a_factor_sets_and_lifts_it_and_the_log_says_so(
        self, alice: User, alice_home: Home
    ) -> None:
        with_totp(alice)
        client = signed_in(alice)
        client.post(self.url(alice_home), {"required": "on"})
        alice_home.refresh_from_db()
        assert alice_home.requires_second_factor is True
        client.post(self.url(alice_home), {})
        alice_home.refresh_from_db()
        assert alice_home.requires_second_factor is False
        actions = list(
            AuditEvent.objects.filter(home_id=alice_home.id)
            .order_by("created_at")
            .values_list("action", flat=True)
        )
        assert actions[-2:] == ["second_factor.required", "second_factor.lifted"]
        log = client.get(reverse("homes:audit", kwargs={"home_id": alice_home.id})).text
        assert "Second factor required of the members" in log

    def test_an_owner_without_a_factor_cannot_lock_themselves_out(
        self, alice: User, alice_home: Home
    ) -> None:
        client = signed_in(alice)
        page = client.post(self.url(alice_home), {"required": "on"}, follow=True)
        assert "Add a second factor to your account first" in page.text
        alice_home.refresh_from_db()
        assert alice_home.requires_second_factor is False
        with pytest.raises(ValidationError):
            services.set_second_factor_requirement(
                alice, alice_home, True, signed_in_with=SignIn(second_factor=False)
            )

    def test_a_member_cannot_set_it(
        self,
        alice: User,
        bob: User,
        alice_home: Home,
        add_member: Callable[[Home, User, Role], Membership],
    ) -> None:
        add_member(alice_home, bob, Role.MEMBER)
        with_totp(bob)
        response = signed_in(bob).post(self.url(alice_home), {"required": "on"})
        assert response.status_code == 403
        alice_home.refresh_from_db()
        assert alice_home.requires_second_factor is False

    def test_the_household_shows_the_rule(self, alice: User, guarded_home: Home) -> None:
        page = signed_in(alice).get(reverse("homes:household", kwargs={"home_id": guarded_home.id}))
        assert "Require a second factor to open this home" in page.text


class TestKeepingTheLastFactor:
    def test_the_app_cannot_be_turned_off_when_it_is_the_last_factor(
        self, alice: User, guarded_home: Home
    ) -> None:
        from allauth.mfa.adapter import get_adapter

        totp = Authenticator.objects.get(user=alice, type=Authenticator.Type.TOTP)
        assert not get_adapter().can_delete_authenticator(totp)
        with_passkey(alice)
        assert get_adapter().can_delete_authenticator(totp)

    def test_the_last_passkey_cannot_be_removed(
        self, bob_member: User, guarded_home: Home, settings: Any
    ) -> None:
        passkey = with_passkey(bob_member)
        client = signed_in(bob_member)
        # The removal asks for the password again; mark this session as freshly signed in.
        session = client.session
        session["account_authentication_methods_user"] = str(bob_member.pk)
        session["account_authentication_methods"] = [
            {"method": "password", "at": time.time(), "reauthenticated": True}
        ]
        session.save()
        url = reverse("mfa_remove_webauthn", kwargs={"pk": passkey.pk})
        refused = client.post(url)
        assert refused.status_code == 302
        assert Authenticator.objects.filter(pk=passkey.pk).exists()
        # The reason is shown on the next page (the list of keys needs a real key to draw).
        assert "before you remove this one" in client.get(reverse("profile")).text

    def test_without_a_home_that_requires_one_the_factor_goes(
        self, bob: User, bob_home: Home
    ) -> None:
        from allauth.mfa.adapter import get_adapter

        passkey = with_passkey(bob)
        assert get_adapter().can_delete_authenticator(passkey)

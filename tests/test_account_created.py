"""Every account created writes `account.created` once, with its way in and nothing else.

One test per way: open sign-up, a sign-in provider (first administrator and member), the
setup screen, an instance invitation, a home invitation, the command line. Each checks the
entry is in the instance log, written once, by the new account, with `by` as its only detail.
"""

import io
from collections.abc import Callable
from typing import Any

import pytest
from django.core.management import call_command
from django.test import Client, override_settings

from housecairn.accounts import creation
from housecairn.accounts.models import User
from housecairn.audit.models import AuditEvent, Scope
from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.instance import services as instance_services
from tests import test_instance_invitations, test_invitations, test_oidc_signup, test_setup_screen
from tests.test_signup import OPEN, sign_up

pytestmark = pytest.mark.django_db


def created_entry(email: str) -> AuditEvent:
    user = User.objects.get(email__iexact=email)
    [entry] = AuditEvent.objects.filter(action="account.created", actor=user)
    assert entry.scope == Scope.INSTANCE
    assert entry.target_user is None
    assert entry.home_id is None
    # Nothing that names the person: the way only.
    assert set(entry.detail) == {"by"}
    assert email.lower() not in str(entry.detail).lower()
    return entry


def test_open_sign_up(client: Client) -> None:
    with override_settings(**OPEN):
        response = sign_up(client, "new@example.com")
    assert response.status_code == 302
    assert created_entry("new@example.com").detail == {"by": "signup"}


class TestSignInProvider:
    @pytest.fixture(autouse=True)
    def _provider(self) -> Any:
        with override_settings(SOCIALACCOUNT_PROVIDERS=test_oidc_signup.OIDC_PROVIDERS):
            yield

    def test_the_first_account_the_administrator(self) -> None:
        test_oidc_signup.sign_in(email="first@example.com", email_verified=True)
        entry = created_entry("first@example.com")
        assert entry.detail == {"by": "oidc"}
        assert entry.actor is not None
        assert entry.actor.is_superuser

    def test_a_member(self, make_user: Callable[..., User]) -> None:
        make_user("admin@example.com", is_staff=True, is_superuser=True)
        with override_settings(HOUSECAIRN_OIDC_SIGNUP="open"):
            test_oidc_signup.sign_in(email="member@example.com", email_verified=True)
        assert created_entry("member@example.com").detail == {"by": "oidc"}


def test_the_setup_screen(client: Client) -> None:
    code = test_setup_screen.issue()
    response = test_setup_screen.submit(client, code)
    assert response.status_code == 302
    assert created_entry("sam@example.com").detail == {"by": "setup_screen"}


def test_an_instance_invitation(make_user: Callable[..., User]) -> None:
    admin = make_user("admin@example.com", is_staff=True, is_superuser=True)
    raw = test_instance_invitations.sent(admin, "new@example.com")
    instance_services.create_account(raw, password="Correct-Horse-9-battery")
    assert created_entry("new@example.com").detail == {"by": "instance_invitation"}


def test_a_home_invitation(alice: User, alice_home: Home) -> None:
    raw = test_invitations.invite_by_email(alice, alice_home, "new@example.com")
    home_services.create_account_for_invitation(raw, password=test_invitations.PASSWORD)
    assert created_entry("new@example.com").detail == {"by": "home_invitation"}


def test_the_command_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Correct-Horse-9-battery")
    call_command("createsuperuser", "--noinput", email="root@example.com", stdout=io.StringIO())
    assert created_entry("root@example.com").detail == {"by": "command"}


def test_an_account_created_by_code_that_names_no_way_is_the_command_line(
    make_user: Callable[..., User],
) -> None:
    make_user("shell@example.com")
    assert created_entry("shell@example.com").detail == {"by": "command"}


def test_the_outer_way_wins() -> None:
    with creation.creating(creation.OIDC), creation.creating(creation.SIGNUP):
        assert creation.current_way() == "oidc"
    assert creation.current_way() == "command"


def test_an_unknown_way_is_refused() -> None:
    with pytest.raises(ValueError, match="Unknown way"), creation.creating("elsewhere"):
        pass


def test_a_restored_account_brings_its_own_log() -> None:
    """`raw` saves (loaddata, the restore of an archive) write no entry."""
    from django.utils import timezone

    now = timezone.now()
    User(email="restored@example.com", updated_at=now).save_base(raw=True)
    assert User.objects.filter(email="restored@example.com").exists()
    assert not AuditEvent.objects.filter(action="account.created").exists()

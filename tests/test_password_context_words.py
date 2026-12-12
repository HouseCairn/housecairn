"""Words tied to the instance or the account are refused in passwords (ASVS V6.1.2, V6.2.11).

Each test names what an implementation without the rule would do wrong.
"""

import html
import io
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from allauth.account.adapter import get_adapter
from allauth.account.forms import default_token_generator
from allauth.account.utils import user_pk_to_url_str
from django.contrib.auth.password_validation import (
    password_validators_help_texts,
    validate_password,
)
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import translation

from housecairn.accounts import antibot, setup
from housecairn.accounts.models import User
from housecairn.accounts.password_validators import (
    MIN_WORD_LENGTH,
    ContextWordValidator,
    context_words,
)
from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.instance import config as instance_config
from housecairn.instance import services as instance_services
from tests.conftest import PASSWORD
from tests.test_signup import OPEN, challenge_of

pytestmark = pytest.mark.django_db

SOUND = "violet-anvil-quietly-orbits-7"
CODE = "password_context_word"
MESSAGE = "word tied to this instance or to your account"


@pytest.fixture(autouse=True)
def _fresh() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


def refused(password: str, user: User | None = None) -> bool:
    try:
        ContextWordValidator().validate(password, user)
    except ValidationError as exc:
        return exc.code == CODE
    return False


def person(**extra: Any) -> User:
    return User(email=extra.pop("email", "someone@example.org"), **extra)


class TestSources:
    def test_the_product_name(self) -> None:
        """Without it `housecairn` would pass: the first word an attacker tries."""
        assert refused("xx-housecairn-xx-1")
        assert refused("xx-HOUSECAIRN-xx-1")

    def test_the_instance_name(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(instance_config, "instance_name", lambda: "Maison Dupont")
        assert refused("Dupont-aaa-bbb-1")
        assert refused("zzz-maison-zzz-1")
        assert not refused(SOUND)

    @override_settings(HOUSECAIRN_SITE_URL="https://cairns.example-hosting.test:8443")
    def test_the_host_of_the_public_address_but_not_its_suffix(self) -> None:
        """The label names the instance; `test`, `https` and the port are not words."""
        assert refused("my-example-hosting-pass-1")
        assert refused("my-cairns-pass-1234")
        assert not refused("my-https-test-8443-quietly")

    @override_settings(HOUSECAIRN_SITE_URL="http://192.0.2.10:8000")
    def test_an_address_in_the_public_url_is_not_a_word(self) -> None:
        assert not refused("a-192-0-2-10-quietly-odd")

    def test_the_local_part_and_the_domain_of_the_address(self) -> None:
        user = person(email="jacqueline.moreau@mailbox.example")
        assert refused("my-jacqueline-secret-1", user)
        assert refused("my-moreau-secret-123", user)
        assert refused("my-mailbox-secret-12", user)
        assert not refused("my-quiet-secret-1234", user)

    def test_the_whole_local_part_when_its_pieces_are_short(self) -> None:
        assert refused("zz-joli-zz-1234", person(email="jo.li@example.org"))

    def test_the_display_name(self) -> None:
        user = person(display_name="Camille Bernard")
        assert refused("x-camille-quietly-1", user)
        assert refused("x-bernard-quietly-1", user)

    def test_the_names_of_the_homes_of_the_account(self, alice: User) -> None:
        home_services.create_home(alice, name="Chalet des Marmottes")
        assert refused("x-marmottes-quietly-1", alice)
        assert refused("x-chalet-quietly-12", alice)
        assert not refused(SOUND, alice)

    def test_the_homes_of_another_account_do_not_count(self, alice: User, bob: User) -> None:
        """A word taken from every home would refuse a password for a neighbour's house."""
        home_services.create_home(alice, name="Chalet des Marmottes")
        assert not refused("x-marmottes-quietly-1", bob)

    def test_a_deleted_home_no_longer_counts(self, alice: User) -> None:
        home = home_services.create_home(alice, name="Chalet des Marmottes")
        Home.objects.get(pk=home.pk).soft_delete()
        assert not refused("x-marmottes-quietly-1", alice)

    def test_the_example_home_of_the_guide_does_not_count(self, alice: User) -> None:
        home = home_services.create_home(alice, name="Chalet des Marmottes")
        Home.objects.filter(pk=home.pk).update(is_example=True)
        assert not refused("x-marmottes-quietly-1", alice)

    def test_an_account_without_homes_has_none_to_compare(self, alice: User) -> None:
        assert not refused(SOUND, alice)

    def test_without_an_account_only_the_instance_words_are_looked_for(self) -> None:
        assert not refused("x-marmottes-quietly-1", None)
        assert refused("x-housecairn-quietly-1", None)


class TestMatching:
    def test_case_is_ignored(self) -> None:
        assert refused("xx-cAmIlLe-xx-12", person(display_name="Camille"))

    def test_accents_are_ignored_on_both_sides(self) -> None:
        assert refused("xx-helene-xx-123", person(display_name="Hélène"))
        assert refused("xx-HÉLÈNE-xx-123", person(display_name="Hélène"))
        assert refused("xx-hélène-xx-123", person(display_name="Helene"))

    @pytest.mark.parametrize(
        "password",
        ["h0usec4irn-xyz-12", "H0U5EC41RN-xyz-1", "h0usec4!rn-xyz-1", "@bc-h0us3c@irn-9"],
    )
    def test_simple_leetspeak(self, password: str) -> None:
        """`1` is read as `i` and as `l`: both spellings of the substitution are caught."""
        assert refused(password)

    def test_separators_inside_the_word(self) -> None:
        assert refused("house-cairn-and-more-1")
        assert refused("house cairn and more 1")

    def test_the_length_threshold(self) -> None:
        """A 3-letter word is never looked for; the 4-letter one is."""
        assert MIN_WORD_LENGTH == 4
        assert not refused("xx-sam-xx-quietly-1", person(display_name="Sam"))
        assert refused("xx-sami-xx-quietly-1", person(display_name="Sami"))
        assert "sam" not in context_words(person(display_name="Sam"))

    def test_a_fragment_of_a_word_is_not_the_word(self) -> None:
        """`cair` and `house` are parts of `housecairn`: the password must hold the word."""
        assert not refused("a-cair-quietly-odd-1")
        assert not refused("a-house-quietly-odd-1")

    def test_a_sound_password_is_accepted(self, alice: User) -> None:
        home_services.create_home(alice, name="Main house")
        assert not refused(SOUND, alice)

    def test_the_other_validators_stay_in_place_and_in_order(self) -> None:
        from django.conf import settings

        names = [v["NAME"].rsplit(".", 1)[-1] for v in settings.AUTH_PASSWORD_VALIDATORS]
        assert names == [
            "UserAttributeSimilarityValidator",
            "MinimumLengthValidator",
            "CommonPasswordValidator",
            "NumericPasswordValidator",
            "ContextWordValidator",
        ]
        assert settings.AUTH_PASSWORD_VALIDATORS[1]["OPTIONS"] == {"min_length": 12}

    def test_django_runs_it(self) -> None:
        with pytest.raises(ValidationError) as caught:
            validate_password("xx-housecairn-xx-1")
        assert CODE in [e.code for e in caught.value.error_list]

    def test_the_help_text_is_listed(self) -> None:
        assert any(
            "name of a home or of the instance" in t for t in password_validators_help_texts()
        )


class TestNoLeak:
    def test_the_message_names_no_word_and_no_account(self, alice: User, bob: User) -> None:
        """The message is the same whatever matched, and quotes no word or name."""
        home_services.create_home(bob, name="Chalet des Marmottes")
        messages = set()
        for password, user in [
            ("x-housecairn-quietly-1", alice),
            ("x-alice-quietly-1234", alice),
            ("x-marmottes-quietly-1", bob),
        ]:
            with pytest.raises(ValidationError) as caught:
                ContextWordValidator().validate(password, user)
            messages.add(str(caught.value.messages[0]))
        assert len(messages) == 1
        text = messages.pop().lower()
        for word in ("housecairn", "alice", "marmottes", "bob", "chalet"):
            assert word not in text

    def test_the_french_message_is_translated(self) -> None:
        with translation.override("fr"):
            with pytest.raises(ValidationError) as caught:
                ContextWordValidator().validate("x-housecairn-quietly-1", None)
            assert "mot lié" in caught.value.messages[0]
            assert "This password" not in caught.value.messages[0]

    def test_the_page_does_not_echo_the_password(self, client: Client) -> None:
        code = setup.issue_code()
        assert code is not None
        bad = "my-Marmottes-housecairn-1"
        response = client.post(
            reverse("setup"),
            {
                "code": code,
                "name": "Sam",
                "email": "sam@example.com",
                "password1": bad,
                "password2": bad,
            },
        )
        assert response.status_code == 400
        assert bad not in html.unescape(response.content.decode())


def says_refused(response: Any) -> bool:
    return MESSAGE in html.unescape(response.content.decode())


def sign_up_with(client: Client, email: str, password: str) -> Any:
    page = client.get(reverse("account_signup")).text
    challenge, bits = challenge_of(page)
    return client.post(
        reverse("account_signup"),
        {
            "email": email,
            "password1": password,
            "password2": password,
            "pow_solution": antibot.solve(challenge, bits),
        },
    )


class TestEveryWayAPasswordIsSet:
    @override_settings(**OPEN)
    def test_open_sign_up_refuses_the_address_and_accepts_a_sound_password(
        self, client: Client
    ) -> None:
        """allauth builds its candidate user from the typed address: it must reach us."""
        email = "marcel.dubois@example.org"
        assert says_refused(sign_up_with(client, email, "xx-marcel-dubois-xx-1"))
        assert not User.objects.filter(email=email).exists()
        assert says_refused(sign_up_with(client, email, "xx-housecairn-xx-quietly-1"))
        assert not User.objects.filter(email=email).exists()
        assert sign_up_with(client, email, SOUND).status_code == 302
        assert User.objects.get(email=email).check_password(SOUND)

    def test_password_change(self, client: Client, alice: User) -> None:
        home_services.create_home(alice, name="Chalet des Marmottes")
        client.force_login(alice)
        for bad in ("xx-alice-xx-quietly-1", "x-marmottes-quietly-1"):
            response = client.post(
                reverse("account_change_password"),
                {"oldpassword": PASSWORD, "password1": bad, "password2": bad},
            )
            assert says_refused(response)
            alice.refresh_from_db()
            assert alice.check_password(PASSWORD)
        ok = client.post(
            reverse("account_change_password"),
            {"oldpassword": PASSWORD, "password1": SOUND, "password2": SOUND},
        )
        assert ok.status_code == 302
        alice.refresh_from_db()
        assert alice.check_password(SOUND)

    def test_password_set_where_there_was_none(self, make_user: Callable[..., User]) -> None:
        user = make_user("sso.person@example.org")
        user.set_unusable_password()
        user.save()
        client = Client()
        client.force_login(user)
        bad = "xx-sso-person-xx-quietly"
        response = client.post(
            reverse("account_set_password"), {"password1": bad, "password2": bad}
        )
        assert says_refused(response)
        user.refresh_from_db()
        assert not user.has_usable_password()

    def test_password_reset(self, client: Client, alice: User) -> None:
        key = f"{user_pk_to_url_str(alice)}-{default_token_generator.make_token(alice)}"
        url = reverse("account_reset_password_from_key", kwargs={"uidb36": "x", "key": "y"})
        landing = client.get(url.replace("x-y", key))
        assert landing.status_code == 302
        bad = "xx-alice-xx-quietly-1"
        response = client.post(landing["Location"], {"password1": bad, "password2": bad})
        assert says_refused(response)
        alice.refresh_from_db()
        assert not alice.check_password(bad)
        ok = client.post(landing["Location"], {"password1": SOUND, "password2": SOUND})
        assert ok.status_code == 302
        alice.refresh_from_db()
        assert alice.check_password(SOUND)

    def test_first_account_screen(self, client: Client) -> None:
        code = setup.issue_code()
        assert code is not None
        bad = "xx-bernard-xx-quietly-1"
        data = {
            "code": code,
            "name": "Camille Bernard",
            "email": "cb@example.org",
            "password1": bad,
            "password2": bad,
        }
        refusal = client.post(reverse("setup"), data)
        assert MESSAGE in html.unescape(refusal.content.decode())
        assert not User.objects.exists()
        data["password1"] = data["password2"] = SOUND
        assert client.post(reverse("setup"), data).status_code == 302
        assert User.objects.get().check_password(SOUND)

    def test_home_invitation(self, client: Client, alice: User, alice_home: Home) -> None:
        email = "paulette.roux@example.org"
        sent: list[str] = []
        home_services.invite(
            alice,
            alice_home,
            email=email,
            role="member",
            delivery=home_services.Delivery(send=lambda _i, raw: sent.append(raw)),
        )
        url = f"/invitations/{sent[0]}/"
        bad = "xx-paulette-xx-quietly-1"
        refusal = client.post(url, {"password1": bad, "password2": bad})
        assert MESSAGE in html.unescape(refusal.content.decode())
        assert not User.objects.filter(email=email).exists()
        ok = client.post(url, {"password1": SOUND, "password2": SOUND})
        assert ok.status_code == 302
        assert User.objects.get(email=email).check_password(SOUND)

    def test_instance_invitation(self, client: Client, alice: User) -> None:
        alice.is_staff = alice.is_superuser = True
        alice.save()
        email = "gaston.petit@example.org"
        sent: list[str] = []
        instance_services.invite(alice, email=email, send=lambda _i, raw: sent.append(raw))
        url = reverse("instance-invitation", kwargs={"token": sent[0]})
        bad = "xx-gaston-xx-quietly-1"
        refusal = client.post(url, {"password1": bad, "password2": bad})
        assert MESSAGE in html.unescape(refusal.content.decode())
        assert not User.objects.filter(email=email).exists()
        ok = client.post(url, {"password1": SOUND, "password2": SOUND})
        assert ok.status_code == 302
        assert User.objects.get(email=email).check_password(SOUND)

    def test_the_admin_creation_command(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """`createsuperuser` runs Django's validators: it refuses, asks again, then accepts."""
        import getpass

        passwords = iter(["xx-housecairn-xx-quietly-1"] * 2 + [SOUND] * 2)
        monkeypatch.setattr(getpass, "getpass", lambda *a, **k: next(passwords))

        def answer(prompt: str = "") -> str:
            return "N" if "Bypass" in prompt else "cmd.admin@example.org"

        monkeypatch.setattr("builtins.input", answer)
        out, err = io.StringIO(), io.StringIO()
        tty = SimpleNamespace(isatty=lambda: True)
        call_command(
            "createsuperuser", interactive=True, stdin=tty, stdout=out, stderr=err, verbosity=1
        )
        assert "word tied to this instance" in err.getvalue() + out.getvalue()
        assert User.objects.get(email="cmd.admin@example.org").check_password(SOUND)

    def test_the_password_command(self, alice: User, monkeypatch: pytest.MonkeyPatch) -> None:
        """`changepassword` also runs Django's validators."""
        import getpass

        passwords = iter(["xx-housecairn-xx-quietly-1"] * 2 + [SOUND] * 2)
        monkeypatch.setattr(getpass, "getpass", lambda *a, **k: next(passwords))
        out, err = io.StringIO(), io.StringIO()
        call_command("changepassword", alice.email, stdout=out, stderr=err)
        assert "word tied to this instance" in err.getvalue() + out.getvalue()
        alice.refresh_from_db()
        assert alice.check_password(SOUND)

    def test_the_adapter_hook_of_allauth(self) -> None:
        with pytest.raises(ValidationError):
            get_adapter().clean_password("xx-housecairn-xx-quietly-1", user=person())

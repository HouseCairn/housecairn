"""The words of Me and sign-in (design/patterns.md, Words; lot T5).

A page opens on its title, a field has a few words of help or none, the detail of a rule is
folded or shown only when it is broken, and what keeps an account safe stays, in short: the
token is a secret, a deletion cannot be undone. The leftovers of T4 are here too: the season's
**Change** link opens a new tab, so the task or project being typed is not lost, and the French
of a deletion reads right for one member as for several.
"""

from collections.abc import Callable

import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse
from django.utils import translation
from django.utils.module_loading import import_string

from housecairn.accounts.forms import NewPasswordHelpMixin, new_password_help
from housecairn.accounts.models import User
from housecairn.homes.models import Home, Membership, Role

pytest_plugins = ("tests.rooms_fixtures",)
pytestmark = pytest.mark.django_db


def get(client: Client, url: str, language: str = "en") -> str:
    response = client.get(url, HTTP_ACCEPT_LANGUAGE=language)
    assert response.status_code == 200
    return response.content.decode()


class TestProfile:
    def test_the_display_name_is_not_explained_twice(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("profile"))
        assert "Your display name is what the other members" not in html
        assert "Shown to your household." in html
        assert "instead of your address" not in html

    def test_an_automatic_language_says_where_it_comes_from(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("profile"))
        assert "Automatic: your browser's language." in html
        assert "default language of the instance" not in html


class TestPassword:
    def test_a_new_password_shows_two_rules_not_five(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("account_change_password"))
        assert "At least 12 characters, not a common password." in html
        assert "entirely numeric" not in html
        assert "name of a home or of the instance" not in html

    def test_every_form_that_sets_a_password_uses_the_short_help(self) -> None:
        for name in ("change_password", "set_password", "reset_password_from_key", "signup"):
            form = import_string(settings.ACCOUNT_FORMS[name])
            assert issubclass(form, NewPasswordHelpMixin), name

    def test_the_help_follows_the_minimum_length(self) -> None:
        assert new_password_help() == "At least 12 characters, not a common password."
        with translation.override("fr"):
            assert new_password_help() == "Au moins 12 caractères, pas un mot de passe courant."


class TestSetup:
    def test_the_first_screen_says_what_to_do_in_one_line(self, client: Client) -> None:
        from tests.test_setup_screen import issue

        issue()
        html = get(client, reverse("setup"))
        assert "Enter the setup code from the server log, then create the admin account." in html
        assert "has no administrator yet" not in html


class TestTokensAndSessions:
    def test_the_tokens_page_keeps_the_secret_in_one_line(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("api-tokens:list"))
        assert "Lets a tool like Home Assistant act for you. Keep it secret." in html
        assert "Revoke a phone you no longer use." in html
        assert "A token cannot create or revoke tokens." not in html

    def test_activity_and_sessions_open_on_one_line(self, signed_in: Client) -> None:
        activity = get(signed_in, reverse("account_activity"))
        assert "Sign-ins and security changes. Only you see this." in activity
        assert "deleted with your account" not in activity
        sessions = get(signed_in, "/accounts/sessions/")
        assert "End a session you don't recognise." in sessions
        assert "The browsers where you are signed in." not in sessions

    def test_deleting_the_account_still_says_it_cannot_be_undone(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("account_delete"))
        assert "Shared homes stay with their members. This cannot be undone." in html


class TestFeedsAndNotifications:
    def test_a_feed_says_it_is_secret_and_folds_what_it_shows(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("calendar:feeds"))
        assert "Keep the address secret: anyone with it sees the tasks." in html
        summary = html.index("What a feed shows")
        assert html.rfind("<details", 0, summary) > html.rfind("</details>", 0, summary)
        assert "never notes, costs or files" in html

    def test_the_notifications_page_opens_on_short_lines(self, signed_in: Client) -> None:
        html = get(signed_in, reverse("notifications:index"))
        assert "Where your reminders go.</p>" in html
        assert "never shown again" not in html
        assert "Sent from this time." in html
        assert "One message a day.</" in html
        assert "instead of one per task" not in html


class TestLeftoversOfTasksAndHomes:
    def test_the_season_link_does_not_leave_the_form(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        for name in ("tasks:create", "projects:create"):
            html = get(signed_in, reverse(name, kwargs={"home_id": alice_home.id}))
            edit = reverse("homes:edit", kwargs={"home_id": alice_home.id})
            link = html[html.index(f'<a href="{edit}"') :].split("</a>")[0]
            assert 'target="_blank"' in link, name
            assert 'rel="noopener"' in link, name
            assert "(opens in a new tab)" in link, name

    @pytest.mark.parametrize(
        ("others", "expected"),
        [
            (0, "seront supprimés pour son seul membre."),
            (1, "seront supprimés pour ses 2 membres."),
        ],
    )
    def test_the_french_of_a_deletion_reads_right_for_one_or_more(
        self,
        signed_in: Client,
        alice_home: Home,
        make_user: Callable[..., User],
        others: int,
        expected: str,
    ) -> None:
        for n in range(others):
            Membership.objects.create(
                home=alice_home, user=make_user(f"member{n}@example.com"), role=Role.MEMBER
            )
        html = get(signed_in, reverse("homes:delete", kwargs={"home_id": alice_home.id}), "fr")
        assert expected in html
        assert "son 1 membre" not in html

    def test_the_french_of_the_required_provider_is_plain(self) -> None:
        with translation.override("fr"):
            text = translation.gettext(
                "Members must sign in through this provider. Set it while signed in through it."
            )
        assert text.endswith("Réglez-le en étant connecté avec ce fournisseur.")

"""The shell of the application (docs/adr/0017, 0104): the bar of five entries, the sheet of the
"+", the entry marked as current, the roots without a back link, More and its Advanced settings."""

import re
from collections.abc import Callable

import pytest
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes import services as home_services
from housecairn.homes.models import Home, Membership, Role
from housecairn.rooms.models import Item, Room

pytest_plugins = ("tests.rooms_fixtures",)

pytestmark = pytest.mark.django_db


def more_groups(html: str) -> list[str]:
    """The headings of the groups of the More page, in order."""
    main = html.split('<main id="main"', 1)[1]
    return re.findall(r'<h2 id="more-[a-z]+">([^<]*)</h2>', main)


def body_class(html: str) -> str:
    """The class attribute of the body of a page."""
    found = re.search(r'<body class="([^"]*)"', html)
    assert found
    return found.group(1)


def main_part(html: str) -> str:
    return html.split('<main id="main"', 1)[1]


class TestMore:
    def titles(self, html: str) -> list[str]:
        """The titles of the rows of the page of More, in order."""
        rows = re.findall(r'<span class="row-title">(.*?)</span>', main_part(html), re.S)
        return [re.sub(r"<[^>]+>|\s+", " ", row).strip() for row in rows]

    def test_the_page_has_seven_entries_then_advanced_settings(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(reverse("more")).content.decode()
        assert self.titles(html) == [
            "Home settings",
            "Household and roles",
            "Problems",
            "Contractors",
            "My account",
            "Notifications",
            "Help",
            "Advanced settings",
        ]
        assert reverse("more-advanced") in main_part(html)

    def test_the_seven_entries_lead_to_their_pages(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        main = main_part(signed_in.get(reverse("more")).content.decode())
        kwargs = {"home_id": alice_home.id}
        for name in ("homes:detail", "homes:household", "reports:list", "tasks:contractors"):
            assert reverse(name, kwargs=kwargs) in main, name
        for name in ("profile", "notifications:index", "account_logout"):
            assert reverse(name) in main, name

    def test_french(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(reverse("more"), headers={"Accept-Language": "fr"}).content.decode()
        assert self.titles(html) == [
            "Réglages du logement",
            "Foyer et rôles",
            "Problèmes signalés",
            "Intervenants",
            "Mon compte",
            "Notifications",
            "Aide",
            "Réglages avancés",
        ]
        security = signed_in.get(
            reverse("more-security"), headers={"Accept-Language": "fr"}
        ).content.decode()
        assert "Sécurité et connexion" in security

    def test_without_a_home_the_home_entries_are_missing(self, signed_in: Client) -> None:
        html = signed_in.get(reverse("more")).content.decode()
        assert self.titles(html) == ["My account", "Notifications", "Help", "Advanced settings"]

    def test_deleting_the_account_is_not_on_more(self, signed_in: Client) -> None:
        main = main_part(signed_in.get(reverse("more")).content.decode())
        assert reverse("account_delete") not in main

    def test_security_ends_with_deleting_the_account(self, signed_in: Client) -> None:
        main = main_part(signed_in.get(reverse("more-security")).content.decode())
        assert reverse("mfa_index") in main
        assert reverse("account_change_password") in main
        assert main.index(reverse("account_delete")) > main.index(
            reverse("account_change_password")
        )
        assert "button-danger" in main


class TestAdvancedSettings:
    def test_it_holds_what_the_page_of_more_does_not(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(reverse("more-advanced")).content.decode()
        assert more_groups(html) == ["Home", "Me", "Help"]
        main = main_part(html)
        for name in (
            "homes:list",
            "display-preferences",
            "calendar:feeds",
            "api-tokens:list",
            "more-security",
            "guide:index",
            "api-docs",
            "about",
        ):
            assert reverse(name) in main, name
        assert reverse("labels:list", kwargs={"home_id": alice_home.id}) in main

    def test_an_administrator_also_sees_the_instance(
        self, client: Client, site_admin: User
    ) -> None:
        client.force_login(site_admin)
        html = client.get(reverse("more-advanced")).content.decode()
        assert more_groups(html) == ["Home", "Me", "Instance", "Help"]
        assert reverse("instance:overview") in main_part(html)

    def test_the_instance_is_for_administrators_only(
        self, client: Client, make_user: Callable[..., User]
    ) -> None:
        client.force_login(make_user("staff@example.com", is_staff=True))
        html = client.get(reverse("more-advanced")).content.decode()
        assert "Instance" not in more_groups(html)
        assert reverse("instance:overview") not in html

    def test_nothing_is_left_without_a_way_in(
        self, client: Client, alice: User, alice_home: Home
    ) -> None:
        # Every destination that was on More is still on the page of More or on this one.
        from housecairn.core import more

        alice.is_staff = alice.is_superuser = True
        alice.save()
        client.force_login(alice)
        shown = main_part(client.get(reverse("more")).content.decode()) + main_part(
            client.get(reverse("more-advanced")).content.decode()
        )
        assert reverse("instance:overview") in shown
        for group in more.groups(alice, alice_home.id):
            for entry in group.entries:
                assert f'href="{entry.url}"' in shown, entry.label

    def test_with_two_homes_my_homes_lists_them(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        home_services.create_home(alice, name="Cottage")
        main = main_part(signed_in.get(reverse("more-advanced")).content.decode())
        assert reverse("homes:list") in main

    def test_it_leads_back_to_more(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(reverse("more-advanced")).content.decode()
        assert 'class="back-link"' in html
        assert f'href="{reverse("more")}"' in main_part(html)

    def test_a_page_of_it_leads_back_to_it(self, signed_in: Client, alice_home: Home) -> None:
        for name in ("api-tokens:list", "calendar:feeds", "more-security", "homes:list"):
            html = signed_in.get(reverse(name)).content.decode()
            assert f'href="{reverse("more-advanced")}"' in main_part(html), name


def bar(html: str) -> list[tuple[str, str, bool]]:
    """(label, address, current) of the entries of the bar, in order."""
    nav = re.search(r'<nav class="nav".*?</nav>', html, re.S)
    assert nav, "no navigation"
    return [
        (re.sub(r"<[^>]+>|\s+", " ", label).strip(), href, "aria-current" in attrs)
        for href, attrs, label in re.findall(
            r'<a class="nav-link[^"]*" href="([^"]*)"([^>]*)>\s*<svg.*?</svg>(.*?)</a>',
            nav[0],
            re.S,
        )
    ]


def lit(html: str) -> list[str]:
    return [label for label, _, here in bar(html) if here]


class TestBar:
    def test_five_entries_in_order(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(reverse("rooms:list", kwargs={"home_id": alice_home.id})).text
        assert [label for label, _, _ in bar(html)] == ["To do", "Home", "Add", "Stock", "More"]

    def test_an_error_page_marks_no_entry(self, signed_in: Client, alice_home: Home) -> None:
        response = signed_in.get(f"/h/{alice_home.id}/no-such-page/")
        assert response.status_code == 404
        html = response.text
        assert [label for label, _, _ in bar(html)] == ["To do", "Home", "Add", "Stock", "More"]
        assert lit(html) == []

    def test_in_a_home_each_entry_opens_its_root(self, signed_in: Client, alice_home: Home) -> None:
        kwargs = {"home_id": alice_home.id}
        html = signed_in.get(reverse("projects:list", kwargs=kwargs)).text
        assert [href for _, href, _ in bar(html)] == [
            reverse("tasks:today", kwargs=kwargs),
            reverse("rooms:list", kwargs=kwargs),
            reverse("add", kwargs=kwargs),
            reverse("stock:list", kwargs=kwargs),
            reverse("more"),
        ]

    def test_outside_a_home_each_entry_opens_its_entry_page(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(reverse("more")).text
        assert [href for _, href, _ in bar(html)] == [
            reverse("index"),
            reverse("rooms"),
            reverse("add", kwargs={"home_id": alice_home.id}),
            reverse("stock"),
            reverse("more"),
        ]

    def test_without_a_home_there_is_no_add_button(self, signed_in: Client) -> None:
        html = signed_in.get(reverse("more")).text
        assert [label for label, _, _ in bar(html)] == ["To do", "Home", "Stock", "More"]
        assert 'id="add-sheet"' not in html

    def test_in_french(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(
            reverse("rooms:list", kwargs={"home_id": alice_home.id}),
            headers={"Accept-Language": "fr"},
        ).text
        assert [label for label, _, _ in bar(html)] == [
            "À faire",
            "Maison",
            "Ajouter",
            "Stock",
            "Plus",
        ]

    def test_the_column_has_the_same_entries_and_no_unfolded_more(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(reverse("rooms:list", kwargs={"home_id": alice_home.id})).text
        assert "nav-drawer" not in html
        assert "nav-sublink" not in html

    def test_no_navigation_signed_out(self, client: Client) -> None:
        assert 'class="nav"' not in client.get(reverse("account_login")).text


class TestAddSheet:
    @pytest.fixture
    def kwargs(self, alice_home: Home) -> dict[str, object]:
        return {"home_id": alice_home.id}

    def targets(self, html: str) -> list[str]:
        block = re.search(r'<ul class="add-list">.*?</ul>', html, re.S)
        assert block, "no sheet"
        return re.findall(r'<a class="add-entry" href="([^"?]*)', block[0])

    def test_a_manager_has_five_entries(self, signed_in: Client, kwargs: dict[str, object]) -> None:
        html = signed_in.get(reverse("add", kwargs=kwargs)).text
        assert self.targets(html) == [
            reverse("tasks:create", kwargs=kwargs),
            reverse("reports:create", kwargs=kwargs),
            reverse("rooms:item-add", kwargs=kwargs),
            reverse("projects:create", kwargs=kwargs),
            reverse("stock:create", kwargs=kwargs),
        ]

    def test_the_sheet_is_a_page_that_works_without_script(
        self, signed_in: Client, kwargs: dict[str, object]
    ) -> None:
        response = signed_in.get(reverse("add", kwargs=kwargs))
        assert response.status_code == 200
        assert "<h1>Add</h1>" in response.text
        # Links to the forms, not buttons that need script.
        for url in self.targets(response.text):
            assert signed_in.get(url).status_code == 200, url

    def test_every_page_carries_the_same_sheet_in_a_dialog(
        self, signed_in: Client, kwargs: dict[str, object]
    ) -> None:
        html = signed_in.get(reverse("tasks:today", kwargs=kwargs)).text
        assert '<dialog id="add-sheet"' in html
        assert 'data-add-sheet="add-sheet"' in html
        assert len(self.targets(html)) == 5

    def sheet(self, html: str) -> str:
        block = re.search(r'<ul class="add-list">.*?</ul>', html, re.S)
        assert block, "no sheet"
        return block[0]

    def test_a_form_opened_from_a_root_comes_back_to_it(
        self, signed_in: Client, kwargs: dict[str, object]
    ) -> None:
        html = signed_in.get(reverse("rooms:list", kwargs=kwargs)).text
        hrefs = re.findall(r'<a class="add-entry" href="([^"]*)"', self.sheet(html))
        assert len(hrefs) == 5
        assert all("next=" in href for href in hrefs)

    def test_from_a_form_or_the_sheet_itself_the_new_record_opens(
        self, signed_in: Client, kwargs: dict[str, object]
    ) -> None:
        # Nothing to come back to, and an address that does not exist is never a place to go back
        # to: the page of an unknown record must not differ from that of a foreign one.
        for page in (reverse("tasks:create", kwargs=kwargs), reverse("add", kwargs=kwargs)):
            assert "next=" not in self.sheet(signed_in.get(page).text), page

    def test_a_member_has_five_entries(
        self,
        client: Client,
        alice_home: Home,
        make_user: Callable[..., User],
        add_member: Callable[[Home, User, Role], Membership],
    ) -> None:
        member = make_user("member@example.com")
        add_member(alice_home, member, Role.MEMBER)
        client.force_login(member)
        html = client.get(reverse("add", kwargs={"home_id": alice_home.id})).text
        assert len(self.targets(html)) == 5

    def test_view_only_keeps_the_report(
        self,
        client: Client,
        alice_home: Home,
        make_user: Callable[..., User],
        add_member: Callable[[Home, User, Role], Membership],
    ) -> None:
        viewer = make_user("viewer@example.com")
        add_member(alice_home, viewer, Role.READ_ONLY)
        client.force_login(viewer)
        kwargs = {"home_id": alice_home.id}
        html = client.get(reverse("add", kwargs=kwargs)).text
        assert self.targets(html) == [reverse("reports:create", kwargs=kwargs)]
        assert client.get(reverse("reports:create", kwargs=kwargs)).status_code == 200
        # The other forms refuse them, so the sheet never offers them.
        assert client.get(reverse("tasks:create", kwargs=kwargs)).status_code == 403

    def test_another_home_is_not_found(
        self, signed_in: Client, make_user: Callable[..., User]
    ) -> None:
        other = home_services.create_home(make_user("other@example.com"), name="Elsewhere")
        assert signed_in.get(reverse("add", kwargs={"home_id": other.id})).status_code == 404

    def test_signed_out_leads_to_sign_in(self, client: Client, alice_home: Home) -> None:
        response = client.get(reverse("add", kwargs={"home_id": alice_home.id}))
        assert response.status_code == 302

    def test_in_french(self, signed_in: Client, kwargs: dict[str, object]) -> None:
        html = signed_in.get(reverse("add", kwargs=kwargs), headers={"Accept-Language": "fr"}).text
        for text in (
            "Une tâche",
            "Un problème à signaler",
            "Un équipement",
            "Un projet",
            "Un article à racheter",
        ):
            assert text in html, text


class TestCurrentEntry:
    @pytest.fixture
    def pages(
        self, alice: User, alice_home: Home, owner_room: Room, owner_item: Item
    ) -> list[tuple[str, str]]:
        from housecairn.projects import services as project_services
        from housecairn.stock import services as stock_services
        from housecairn.tasks import services as task_services

        h = {"home_id": alice_home.id}
        task = task_services.create_task(alice, alice_home, title="Filter")
        project = project_services.create_project(alice, alice_home, title="Bathroom")
        article = stock_services.create_article(alice, alice_home, name="Bulbs")
        return [
            (reverse("tasks:today", kwargs=h), "To do"),
            (reverse("tasks:list", kwargs=h), "To do"),
            (reverse("tasks:detail", kwargs={**h, "task_id": task.id}), "To do"),
            (reverse("tasks:create", kwargs=h), "To do"),
            (reverse("calendar:week"), "To do"),
            (reverse("rooms:list", kwargs=h), "Home"),
            (reverse("rooms:items", kwargs=h), "Home"),
            (reverse("rooms:detail", kwargs={**h, "room_id": owner_room.id}), "Home"),
            (reverse("rooms:item-detail", kwargs={**h, "item_id": owner_item.id}), "Home"),
            (reverse("stock:list", kwargs=h), "Stock"),
            (reverse("stock:detail", kwargs={**h, "article_id": article.id}), "Stock"),
            (reverse("projects:list", kwargs=h), "Home"),
            (reverse("projects:detail", kwargs={**h, "project_id": project.id}), "Home"),
            (reverse("budget:overview", kwargs=h), "Home"),
            (reverse("budget:rooms", kwargs=h), "Home"),
            (reverse("budget:projects", kwargs=h), "Home"),
            (reverse("budget:tasks", kwargs=h), "Home"),
            (reverse("more"), "More"),
            (reverse("more-advanced"), "More"),
            (reverse("homes:detail", kwargs=h), "More"),
            (reverse("homes:household", kwargs=h), "More"),
            (reverse("reports:list", kwargs=h), "More"),
            (reverse("labels:list", kwargs=h), "More"),
            (reverse("tasks:contractors", kwargs=h), "More"),
            (reverse("display-preferences"), "More"),
            (reverse("calendar:feeds"), "More"),
            (reverse("notifications:index"), "More"),
            (reverse("more-security"), "More"),
        ]

    def test_the_page_of_the_plus_marks_no_entry(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(reverse("add", kwargs={"home_id": alice_home.id})).text
        assert lit(html) == []

    def test_each_page_marks_the_section_of_its_place_in_the_tree(
        self, signed_in: Client, pages: list[tuple[str, str]]
    ) -> None:
        for url, section in pages:
            response = signed_in.get(url)
            assert response.status_code == 200, url
            assert lit(response.text) == [section], url


class TestRoots:
    def test_a_root_of_a_section_has_no_back_link(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        h = {"home_id": alice_home.id}
        roots = [
            reverse("tasks:today", kwargs=h),
            reverse("tasks:list", kwargs=h),
            reverse("tasks:list", kwargs=h) + "?status=done",
            reverse("calendar:week"),
            reverse("rooms:list", kwargs=h),
            reverse("stock:list", kwargs=h),
            reverse("projects:list", kwargs=h),
            reverse("projects:list", kwargs=h) + "?view=ideas",
            reverse("projects:list", kwargs=h) + "?view=finished",
            reverse("budget:overview", kwargs=h),
            reverse("budget:rooms", kwargs=h),
            reverse("budget:projects", kwargs=h),
            reverse("budget:tasks", kwargs=h),
            reverse("more"),
        ]
        for url in roots:
            response = signed_in.get(url)
            assert response.status_code == 200, url
            assert 'class="back-link"' not in response.text, url
            # The brand stays in the bar of a root, on a phone too (design/patterns.md, Header).
            assert "subpage" not in body_class(response.text), url

    def test_a_page_below_a_root_keeps_its_back_link(
        self, signed_in: Client, alice: User, alice_home: Home, owner_room: Room
    ) -> None:
        h = {"home_id": alice_home.id}
        for url in (
            reverse("rooms:detail", kwargs={**h, "room_id": owner_room.id}),
            reverse("tasks:create", kwargs=h),
            reverse("more-security"),
            reverse("more-advanced"),
            reverse("notifications:index"),
            reverse("add", kwargs=h),
        ):
            assert 'class="back-link"' in signed_in.get(url).text, url

    def test_a_page_below_a_root_starts_with_its_title_on_a_phone(
        self, signed_in: Client, alice_home: Home, owner_room: Room
    ) -> None:
        # `subpage` hides the brand on a phone (shell.css): the page starts with its back link.
        h = {"home_id": alice_home.id}
        for url in (
            reverse("rooms:detail", kwargs={**h, "room_id": owner_room.id}),
            reverse("tasks:create", kwargs=h),
            reverse("reports:create", kwargs=h),
            reverse("more-security"),
        ):
            assert "subpage" in body_class(signed_in.get(url).text), url

    def test_a_form_keeps_its_button_at_hand(self, signed_in: Client, alice_home: Home) -> None:
        html = signed_in.get(reverse("tasks:create", kwargs={"home_id": alice_home.id})).text
        assert 'class="form-submit"' in html

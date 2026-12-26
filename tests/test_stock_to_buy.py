"""To buy, the top of Stock: what is worked out, "Bought", the add by name, roles, isolation."""

import datetime
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from housecairn.accounts.models import User
from housecairn.homes import services as home_services
from housecairn.homes.models import Home
from housecairn.stock import services, to_buy
from housecairn.stock.models import Article
from housecairn.tasks import agenda, materials
from housecairn.tasks import services as task_services
from housecairn.tasks.models import Task
from tests.tasks_fixtures import TODAY

pytest_plugins = ("tests.tasks_fixtures", "tests.stock_fixtures")
pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root", "frozen_today")]


def url(name: str, home: Home, **kwargs: object) -> str:
    return reverse(f"stock:{name}", kwargs={"home_id": home.id, **kwargs})


def entry(actor: User, article: Article, quantity: str) -> None:
    services.record_movement(actor, article, kind="entry", quantity=Decimal(quantity))


def names(home: Home) -> list[str]:
    return [row.article.name for row in to_buy.rows_of(home, day=TODAY)]


@pytest.fixture
def filter_(alice: User, alice_home: Home) -> Article:
    """At its threshold: low."""
    article = services.create_article(
        alice, alice_home, name="Furnace filter", unit="piece", threshold=Decimal("2")
    )
    entry(alice, article, "2")
    return article


@pytest.fixture
def paint(alice: User, alice_home: Home) -> Article:
    return services.create_article(alice, alice_home, name="Paint", unit="litre")


class TestWhatIsToBuy:
    def test_an_item_at_its_threshold_is_on_the_list_and_above_it_is_not(
        self, alice: User, filter_: Article
    ) -> None:
        home = filter_.home
        [row] = to_buy.rows_of(home, day=TODAY)
        assert (row.low, row.stock, row.needs, row.wanted) == (True, Decimal("2"), [], None)
        entry(alice, filter_, "1")
        assert names(home) == []

    def test_an_item_without_a_threshold_is_never_low(self, alice: User, paint: Article) -> None:
        assert names(paint.home) == []

    def test_a_task_due_soon_that_needs_more_than_the_stock_puts_the_item_on_the_list(
        self, alice: User, alice_home: Home, paint: Article, owner_task: Task
    ) -> None:
        materials.add_material(alice, owner_task, paint, Decimal("3"))
        entry(alice, paint, "1")
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        assert (row.article, row.low, row.missing, row.proposed) == (
            paint,
            False,
            Decimal("2"),
            Decimal("2"),
        )
        assert [need.title for need in row.needs] == ["Change the smoke detector battery"]
        entry(alice, paint, "2")
        assert names(alice_home) == []

    def test_a_task_beyond_thirty_days_does_not_count(
        self, alice: User, alice_home: Home, paint: Article
    ) -> None:
        later = task_services.create_task(
            alice,
            alice_home,
            title="Repaint",
            due_on=TODAY + datetime.timedelta(days=31),
            repeat_mode="once",
        )
        materials.add_material(alice, later, paint, Decimal("3"))
        assert names(alice_home) == []
        near = task_services.create_task(
            alice,
            alice_home,
            title="Touch up",
            due_on=TODAY + datetime.timedelta(days=30),
            repeat_mode="once",
        )
        materials.add_material(alice, near, paint, Decimal("1"))
        assert names(alice_home) == ["Paint"]

    def test_the_list_runs_low_first_then_what_tasks_need_then_what_was_asked(
        self, alice: User, alice_home: Home, filter_: Article, paint: Article, owner_task: Task
    ) -> None:
        asked = services.create_article(alice, alice_home, name="Anode")
        to_buy.want(alice, asked, Decimal("1"))
        materials.add_material(alice, owner_task, paint, Decimal("1"))
        assert names(alice_home) == ["Furnace filter", "Paint", "Anode"]

    def test_the_quantity_proposed_takes_a_low_item_off_the_list_once_bought(
        self, alice: User, alice_home: Home
    ) -> None:
        article = services.create_article(alice, alice_home, name="Bulb", threshold=Decimal("5"))
        entry(alice, article, "1")
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        assert row.proposed == Decimal("5")
        to_buy.bought(alice, article, row.proposed, seen=row.stock)
        assert names(alice_home) == []

    def test_the_quantity_proposed_covers_the_threshold_and_the_task_due_soon(
        self, alice: User, alice_home: Home, filter_: Article, owner_task: Task
    ) -> None:
        # Threshold 2, stock 2, a task that takes 3: after buying and the task, above 2.
        materials.add_material(alice, owner_task, filter_, Decimal("3"))
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        assert row.proposed == Decimal("4")
        to_buy.bought(alice, filter_, row.proposed, seen=row.stock)
        assert names(alice_home) == []
        assert services.quantity_of(filter_) - Decimal("3") > filter_.threshold

    def test_a_need_the_stock_covers_still_counts_in_the_quantity_proposed(
        self, alice: User, alice_home: Home, owner_task: Task
    ) -> None:
        article = services.create_article(alice, alice_home, name="Bulb", threshold=Decimal("5"))
        entry(alice, article, "2")
        materials.add_material(alice, owner_task, article, Decimal("1"))
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        to_buy.bought(alice, article, row.proposed, seen=row.stock)
        assert names(alice_home) == []
        assert services.quantity_of(article) - Decimal("1") > article.threshold


class TestAskedByHand:
    def test_a_stock_item_is_put_on_the_list_whatever_its_stock_and_bought_takes_it_off(
        self, alice: User, alice_home: Home, paint: Article
    ) -> None:
        entry(alice, paint, "10")
        to_buy.want(alice, paint, Decimal("2"))
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        assert (row.wanted, row.proposed) == (Decimal("2"), Decimal("2"))
        to_buy.bought(alice, paint, Decimal("2"), seen=Decimal("10"))
        paint.refresh_from_db()
        assert paint.wanted_quantity is None
        assert services.quantity_of(paint) == Decimal("12")
        assert names(alice_home) == []

    def test_any_entry_in_stock_settles_the_request(
        self, alice: User, alice_home: Home, paint: Article
    ) -> None:
        to_buy.want(alice, paint, Decimal("2"))
        entry(alice, paint, "1")
        paint.refresh_from_db()
        assert paint.wanted_quantity is None

    def test_an_exit_keeps_the_request(self, alice: User, alice_home: Home, paint: Article) -> None:
        entry(alice, paint, "3")
        to_buy.want(alice, paint, Decimal("2"))
        services.record_movement(alice, paint, kind="exit", quantity=Decimal("1"))
        paint.refresh_from_db()
        assert paint.wanted_quantity == Decimal("2")

    def test_a_name_makes_the_stock_item_when_there_is_none_and_finds_it_otherwise(
        self, alice: User, alice_home: Home, paint: Article
    ) -> None:
        made = to_buy.want_by_name(alice, alice_home, "  GU10   bulb ", Decimal("4"))
        assert (made.name, made.wanted_quantity) == ("GU10 bulb", Decimal("4"))
        again = to_buy.want_by_name(alice, alice_home, "paint", Decimal("1"))
        assert again.pk == paint.pk
        assert Article.objects.filter(home=alice_home).count() == 2

    @pytest.mark.parametrize("quantity", ["0", "-1"])
    def test_a_quantity_of_zero_or_less_is_refused(
        self, alice: User, alice_home: Home, paint: Article, quantity: str
    ) -> None:
        with pytest.raises(ValidationError):
            to_buy.want(alice, paint, Decimal(quantity))
        with pytest.raises(ValidationError):
            to_buy.bought(alice, paint, Decimal(quantity), seen=Decimal("0"))

    def test_a_name_must_say_something(self, alice: User, alice_home: Home) -> None:
        with pytest.raises(ValidationError):
            to_buy.want_by_name(alice, alice_home, "   ", Decimal("1"))


class TestScreen:
    def test_stock_opens_on_to_buy(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        html = signed_in.get(url("list", alice_home)).content.decode()
        assert html.index('id="to-buy-title"') < html.index("All stock")
        assert "Running low" in html
        assert url("bought", alice_home, article_id=filter_.id) in html

    def test_a_search_shows_the_stock_without_the_section(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        html = signed_in.get(url("list", alice_home), {"q": "furnace"}).content.decode()
        assert "to-buy-title" not in html
        assert "Furnace filter" in html

    def test_a_home_without_stock_does_not_show_the_section(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        html = signed_in.get(url("list", alice_home)).content.decode()
        assert "to-buy-title" not in html
        assert "No stock item yet." in html

    def test_nothing_to_buy_says_so_and_still_offers_to_add(
        self, signed_in: Client, alice_home: Home, paint: Article
    ) -> None:
        html = signed_in.get(url("list", alice_home)).content.decode()
        assert "Nothing to buy." in html
        assert url("to-buy-add", alice_home) in html

    def test_bought_brings_the_quantity_into_stock(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        response = signed_in.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "3", "seen": "2"}
        )
        assert response.status_code == 302
        assert services.quantity_of(filter_) == Decimal("5")
        assert names(alice_home) == []

    def test_a_second_sending_of_bought_writes_nothing_and_says_so(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        route = url("bought", alice_home, article_id=filter_.id)
        form = {"quantity": "3", "seen": "2"}
        signed_in.post(route, form)
        response = signed_in.post(route, form, follow=True)
        assert services.quantity_of(filter_) == Decimal("5")
        assert "Already added to stock." in response.content.decode()
        assert services.movements_of(alice_home).filter(article=filter_, kind="entry").count() == 2

    def test_bought_in_french_reads_the_stock_the_page_sent(
        self, signed_in: Client, alice: User, alice_home: Home, filter_: Article
    ) -> None:
        services.record_movement(alice, filter_, kind="inventory", quantity=Decimal("1.5"))
        page = signed_in.get(url("list", alice_home), headers={"accept-language": "fr"})
        assert 'name="seen" value="1.5' in page.content.decode()
        signed_in.post(
            url("bought", alice_home, article_id=filter_.id),
            {"quantity": "3,5", "seen": "1.50"},
            headers={"accept-language": "fr"},
        )
        assert services.quantity_of(filter_) == Decimal("5")

    def test_a_bought_without_the_stock_seen_is_refused(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        signed_in.post(url("bought", alice_home, article_id=filter_.id), {"quantity": "3"})
        assert services.quantity_of(filter_) == Decimal("2")

    def test_the_banner_after_bought_undoes_it_once(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        signed_in.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "3", "seen": "2"}
        )
        page = signed_in.get(url("list", alice_home)).content.decode()
        movement = services.movements_of(alice_home).filter(article=filter_).latest("created_at")
        undo = url("bought-undo", alice_home, movement_id=movement.id)
        assert undo in page
        assert "Added to stock." in page
        assert undo not in signed_in.get(url("list", alice_home)).content.decode()
        signed_in.post(undo, {"wanted": ""})
        signed_in.post(undo, {"wanted": ""})
        assert services.quantity_of(filter_) == Decimal("2")
        assert names(alice_home) == ["Furnace filter"]

    def test_undo_puts_back_the_request_by_hand(
        self, signed_in: Client, alice: User, alice_home: Home, paint: Article
    ) -> None:
        to_buy.want(alice, paint, Decimal("2"))
        signed_in.post(
            url("bought", alice_home, article_id=paint.id), {"quantity": "2", "seen": "0"}
        )
        paint.refresh_from_db()
        assert paint.wanted_quantity is None
        movement = services.movements_of(alice_home).filter(article=paint).latest("created_at")
        signed_in.post(url("bought-undo", alice_home, movement_id=movement.id), {"wanted": "2"})
        paint.refresh_from_db()
        assert paint.wanted_quantity == Decimal("2")
        assert services.quantity_of(paint) == Decimal("0")

    def test_undo_is_refused_when_the_stock_no_longer_holds_it(
        self, signed_in: Client, alice: User, alice_home: Home, filter_: Article
    ) -> None:
        signed_in.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "3", "seen": "2"}
        )
        services.record_movement(alice, filter_, kind="exit", quantity=Decimal("4"))
        movement = (
            services.movements_of(alice_home)
            .filter(article=filter_, kind="entry")
            .latest("created_at")
        )
        response = signed_in.post(
            url("bought-undo", alice_home, movement_id=movement.id), {}, follow=True
        )
        assert services.quantity_of(filter_) == Decimal("1")
        assert "Only 1 in stock" in response.content.decode()

    def test_the_list_is_shared_as_text(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        html = signed_in.get(url("list", alice_home)).content.decode()
        assert "Share the list" in html
        assert "- Furnace filter: 1 piece" in html or "- Furnace filter: 1" in html

    def test_all_stock_offers_a_plus_on_each_row_not_yet_on_the_list(
        self, signed_in: Client, alice_home: Home, filter_: Article, paint: Article
    ) -> None:
        html = signed_in.get(url("list", alice_home)).content.decode()
        assert url("want", alice_home, article_id=paint.id) in html
        assert html.count(url("want", alice_home, article_id=filter_.id)) == 0
        response = signed_in.post(
            url("want", alice_home, article_id=paint.id), {"quantity": "1", "from": "list"}
        )
        assert response.headers["Location"].startswith(url("list", alice_home))
        assert names(alice_home) == ["Furnace filter", "Paint"]

    def test_a_name_in_other_case_finds_the_stock_item_even_with_an_accent(
        self, alice: User, alice_home: Home
    ) -> None:
        sponge = services.create_article(alice, alice_home, name="Éponge")
        found = to_buy.want_by_name(alice, alice_home, "éponge", Decimal("1"))
        assert found.pk == sponge.pk

    def test_a_bad_quantity_changes_nothing_and_says_so(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        response = signed_in.post(
            url("bought", alice_home, article_id=filter_.id),
            {"quantity": "0", "seen": "2"},
            follow=True,
        )
        assert services.quantity_of(filter_) == Decimal("2")
        assert "more than zero" in response.content.decode()

    def test_the_add_form_creates_by_name(self, signed_in: Client, alice_home: Home) -> None:
        signed_in.post(url("to-buy-add", alice_home), {"name": "Silicone", "quantity": "2"})
        assert names(alice_home) == ["Silicone"]

    def test_the_stock_item_page_adds_it_to_the_list(
        self, signed_in: Client, alice_home: Home, paint: Article
    ) -> None:
        page = url("detail", alice_home, article_id=paint.id)
        assert url("want", alice_home, article_id=paint.id) in signed_in.get(page).content.decode()
        response = signed_in.post(url("want", alice_home, article_id=paint.id), {"quantity": "1"})
        assert response.headers["Location"].startswith(page)
        assert names(alice_home) == ["Paint"]
        assert url("want", alice_home, article_id=paint.id) not in (
            signed_in.get(page).content.decode()
        )


class TestRolesAndHomes:
    ROUTES = ("bought", "want")

    @pytest.mark.parametrize("route", ROUTES)
    def test_view_only_members_see_the_list_and_cannot_change_it(
        self,
        client: Client,
        reader: User,
        alice_home: Home,
        filter_: Article,
        route: str,
    ) -> None:
        client.force_login(reader)
        html = client.get(url("list", alice_home)).content.decode()
        assert "Furnace filter" in html
        assert "to-buy-add" not in html
        assert "/bought/" not in html
        response = client.post(
            url(route, alice_home, article_id=filter_.id), {"quantity": "1", "seen": "2"}
        )
        assert response.status_code == 403
        assert (
            client.post(url("to-buy-add", alice_home), {"name": "X", "quantity": "1"}).status_code
            == 403
        )
        assert services.quantity_of(filter_) == Decimal("2")

    def test_a_member_can_buy(
        self, client: Client, member: User, alice_home: Home, filter_: Article
    ) -> None:
        client.force_login(member)
        client.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "1", "seen": "2"}
        )
        assert services.quantity_of(filter_) == Decimal("3")

    def test_services_refuse_a_reader(
        self, reader: User, alice_home: Home, filter_: Article
    ) -> None:
        with pytest.raises(PermissionDenied):
            to_buy.bought(reader, filter_, Decimal("1"), seen=Decimal("2"))
        with pytest.raises(PermissionDenied):
            to_buy.want_by_name(reader, alice_home, "X", Decimal("1"))

    def test_another_home_sees_none_of_it_and_cannot_act_on_it(
        self, client: Client, bob: User, bob_home: Home, alice_home: Home, filter_: Article
    ) -> None:
        client.force_login(bob)
        assert "Furnace filter" not in client.get(url("list", bob_home)).content.decode()
        assert names(bob_home) == []
        # The article of another home, through the address of one's own home or of theirs.
        assert (
            client.post(
                url("bought", bob_home, article_id=filter_.id), {"quantity": "1", "seen": "2"}
            ).status_code
            == 404
        )
        assert client.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "1", "seen": "2"}
        ).status_code in {403, 404}
        assert services.quantity_of(filter_) == Decimal("2")

    def test_a_task_of_another_home_never_counts(
        self, alice: User, bob: User, bob_home: Home, filter_: Article, paint: Article
    ) -> None:
        theirs = task_services.create_task(
            bob, bob_home, title="Theirs", due_on=TODAY, repeat_mode="once"
        )
        assert theirs.home_id == bob_home.id
        assert names(bob_home) == []


class TestTodayBanner:
    def test_a_task_due_this_week_that_lacks_stock_is_announced_once_with_its_name(
        self, alice: User, alice_home: Home, paint: Article, filter_: Article
    ) -> None:
        soon = task_services.create_task(
            alice,
            alice_home,
            title="Repaint the hall",
            due_on=TODAY + datetime.timedelta(days=3),
            repeat_mode="once",
        )
        materials.add_material(alice, soon, paint, Decimal("2"))
        materials.add_material(alice, soon, filter_, Decimal("1"))
        notice = agenda.restock_notice(alice_home, day=TODAY)
        assert notice is not None
        assert (notice.count, notice.task_title) == (1, "Repaint the hall")
        entry(alice, paint, "2")
        assert agenda.restock_notice(alice_home, day=TODAY) is None

    def test_a_task_in_three_weeks_is_not_announced_on_today(
        self, alice: User, alice_home: Home, paint: Article
    ) -> None:
        later = task_services.create_task(
            alice,
            alice_home,
            title="Later",
            due_on=TODAY + datetime.timedelta(days=21),
            repeat_mode="once",
        )
        materials.add_material(alice, later, paint, Decimal("2"))
        assert names(alice_home) == ["Paint"]
        assert agenda.restock_notice(alice_home, day=TODAY) is None

    def test_the_banner_links_to_stock(
        self, signed_in: Client, alice: User, alice_home: Home, paint: Article
    ) -> None:
        soon = task_services.create_task(
            alice, alice_home, title="Repaint", due_on=TODAY, repeat_mode="once"
        )
        materials.add_material(alice, soon, paint, Decimal("2"))
        html = signed_in.get(
            reverse("tasks:today", kwargs={"home_id": alice_home.id})
        ).content.decode()
        assert "1 stock item to buy before “Repaint”" in html
        assert url("list", alice_home) in html


class TestCountOnStockEntry:
    """The count on the Stock entry of the bar and the column (docs/adr/0108)."""

    LABEL = 'aria-label="Stock, {n} to buy"'

    def nav(self, html: str) -> str:
        return html.split('<nav class="nav"', 1)[1].split("</nav>", 1)[0]

    def test_the_entry_carries_the_count_with_a_name_that_says_it(
        self, signed_in: Client, alice_home: Home, filter_: Article, paint: Article
    ) -> None:
        to_buy.want(filter_.home.memberships.get().user, paint, Decimal("1"))
        html = signed_in.get(
            reverse("rooms:list", kwargs={"home_id": alice_home.id})
        ).content.decode()
        bar = self.nav(html)
        assert self.LABEL.format(n=2) in bar
        assert '<span class="nav-count" aria-hidden="true">2</span>' in bar

    def test_it_is_the_same_on_every_page_of_the_shell(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        for page in (reverse("more"), url("list", alice_home), reverse("index")):
            response = signed_in.get(page, follow=True)
            assert self.LABEL.format(n=1) in self.nav(response.content.decode()), page

    def test_nothing_is_shown_at_zero(
        self, signed_in: Client, alice: User, alice_home: Home, filter_: Article
    ) -> None:
        entry(alice, filter_, "1")
        bar = self.nav(signed_in.get(url("list", alice_home)).content.decode())
        assert "nav-count" not in bar
        assert "to buy" not in bar

    def test_it_is_read_in_french(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        html = signed_in.get(url("list", alice_home), headers={"Accept-Language": "fr"})
        assert 'aria-label="Stock, 1 à acheter"' in self.nav(html.content.decode())

    def test_a_big_count_is_capped_on_the_pill_but_not_in_the_name(
        self, signed_in: Client, alice: User, alice_home: Home
    ) -> None:
        for number in range(100):
            to_buy.want_by_name(alice, alice_home, f"Item {number}", Decimal("1"))
        bar = self.nav(signed_in.get(url("list", alice_home)).content.decode())
        assert ">99+</span>" in bar
        assert self.LABEL.format(n=100) in bar

    def test_only_the_home_of_the_page_is_counted(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        bob: User,
        bob_home: Home,
        filter_: Article,
        foreign_article: Article,
    ) -> None:
        cottage = home_services.create_home(alice, name="Cottage")
        to_buy.want_by_name(alice, cottage, "Salt", Decimal("1"))
        to_buy.want_by_name(alice, cottage, "Pepper", Decimal("1"))
        to_buy.want(bob, foreign_article, Decimal("1"))
        main = self.nav(signed_in.get(url("list", alice_home)).content.decode())
        other = self.nav(signed_in.get(url("list", cottage)).content.decode())
        assert self.LABEL.format(n=1) in main
        assert self.LABEL.format(n=2) in other
        # A home of someone else is no home of the person: its address leads nowhere.
        assert signed_in.get(url("list", bob_home)).status_code == 404

    def test_a_page_without_a_home_in_its_address_counts_the_current_home(
        self, signed_in: Client, alice: User, alice_home: Home, filter_: Article
    ) -> None:
        cottage = home_services.create_home(alice, name="Cottage")
        to_buy.want_by_name(alice, cottage, "Salt", Decimal("1"))
        from housecairn.homes import current

        session = signed_in.session
        session[current.HOME_KEY] = str(cottage.id)
        session.save()
        bar = self.nav(signed_in.get(reverse("more")).content.decode())
        assert self.LABEL.format(n=1) in bar
        session[current.HOME_KEY] = str(alice_home.id)
        session.save()
        assert self.LABEL.format(n=1) in self.nav(signed_in.get(reverse("more")).content.decode())

    def test_a_view_only_member_sees_the_count(
        self, client: Client, reader: User, alice_home: Home, filter_: Article
    ) -> None:
        client.force_login(reader)
        bar = self.nav(client.get(url("list", alice_home)).content.decode())
        assert self.LABEL.format(n=1) in bar

    def test_a_page_without_the_bar_works_nothing_out(self, client: Client) -> None:
        with CaptureQueriesContext(connection) as queries:
            response = client.get(reverse("account_login"))
        assert response.status_code == 200
        assert not [q for q in queries if "stock_article" in q["sql"]]

    def test_the_count_adds_a_constant_number_of_queries(
        self, signed_in: Client, alice: User, alice_home: Home, filter_: Article
    ) -> None:
        page = reverse("more")
        signed_in.get(page)

        def stock_queries() -> int:
            with CaptureQueriesContext(connection) as queries:
                signed_in.get(page)
            return len([q for q in queries if "stock_" in q["sql"] or "tasks_" in q["sql"]])

        few = stock_queries()
        for number in range(15):
            to_buy.want_by_name(alice, alice_home, f"Item {number}", Decimal("1"))
        assert stock_queries() == few

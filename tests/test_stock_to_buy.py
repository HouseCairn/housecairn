"""To buy, the top of Stock: what is worked out, "Bought", the add by name, roles, isolation."""

import datetime
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.urls import reverse

from housecairn.accounts.models import User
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

    def test_the_quantity_proposed_brings_a_low_item_back_above_its_threshold(
        self, alice: User, alice_home: Home
    ) -> None:
        article = services.create_article(alice, alice_home, name="Bulb", threshold=Decimal("5"))
        entry(alice, article, "1")
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        assert row.proposed == Decimal("4")


class TestAskedByHand:
    def test_a_stock_item_is_put_on_the_list_whatever_its_stock_and_bought_takes_it_off(
        self, alice: User, alice_home: Home, paint: Article
    ) -> None:
        entry(alice, paint, "10")
        to_buy.want(alice, paint, Decimal("2"))
        [row] = to_buy.rows_of(alice_home, day=TODAY)
        assert (row.wanted, row.proposed) == (Decimal("2"), Decimal("2"))
        to_buy.bought(alice, paint, Decimal("2"))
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
            to_buy.bought(alice, paint, Decimal(quantity))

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
            url("bought", alice_home, article_id=filter_.id), {"quantity": "3"}
        )
        assert response.status_code == 302
        assert services.quantity_of(filter_) == Decimal("5")
        assert names(alice_home) == []

    def test_a_bad_quantity_changes_nothing_and_says_so(
        self, signed_in: Client, alice_home: Home, filter_: Article
    ) -> None:
        response = signed_in.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "0"}, follow=True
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
        response = client.post(url(route, alice_home, article_id=filter_.id), {"quantity": "1"})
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
        client.post(url("bought", alice_home, article_id=filter_.id), {"quantity": "1"})
        assert services.quantity_of(filter_) == Decimal("3")

    def test_services_refuse_a_reader(
        self, reader: User, alice_home: Home, filter_: Article
    ) -> None:
        with pytest.raises(PermissionDenied):
            to_buy.bought(reader, filter_, Decimal("1"))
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
                url("bought", bob_home, article_id=filter_.id), {"quantity": "1"}
            ).status_code
            == 404
        )
        assert client.post(
            url("bought", alice_home, article_id=filter_.id), {"quantity": "1"}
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

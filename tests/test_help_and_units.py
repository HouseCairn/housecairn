"""The unit in the amount box, the folded help block and the line under a file field.

design/patterns.md, Words: a unit is shown in the field (`core.widgets.MoneyInput`, turned on
by the tag `currency_in_fields`), help that explains a rule is folded and closed by default
(`components/how_counted.html`), and a file field says its limits in one short line
(`components/upload_help.html`). These tests keep what a screen reader and a page without
script rely on: the symbol is tied to its box by `aria-describedby`, and the help block is a
native `details` that starts closed.
"""

from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any

import pytest
from django import forms
from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import Client
from django.urls import reverse
from django.utils import translation

from housecairn.accounts.models import User
from housecairn.core.forms import MoneyField
from housecairn.core.widgets import MoneyInput
from housecairn.homes.models import Home
from housecairn.projects.models import Project
from housecairn.stock.models import Article
from housecairn.tasks import services as task_services
from housecairn.tasks.models import Occurrence

pytest_plugins = (
    "tests.rooms_fixtures",
    "tests.projects_fixtures",
    "tests.stock_fixtures",
)

TEN_MB = 10 * 1024 * 1024


class _Tags(HTMLParser):
    """Every start tag with its attributes, and the text of each element that has an id."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text_by_id: dict[str, str] = {}
        self._open: list[str | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if tag not in {"input", "br", "img", "meta", "link"}:
            identifier = attributes.get("id")
            self._open.append(identifier)
            if identifier:
                self.text_by_id[identifier] = ""

    def handle_endtag(self, tag: str) -> None:
        if tag not in {"input", "br", "img", "meta", "link"} and self._open:
            self._open.pop()

    def handle_data(self, data: str) -> None:
        for identifier in self._open:
            if identifier:
                self.text_by_id[identifier] += data

    def find(self, tag: str, **wanted: str) -> list[dict[str, str | None]]:
        return [
            attrs
            for name, attrs in self.tags
            if name == tag and all(attrs.get(key) == value for key, value in wanted.items())
        ]


def parse(html: str) -> _Tags:
    page = _Tags()
    page.feed(html)
    return page


def plain(text: str) -> str:
    """The text as a reader sees it: one ordinary space between words."""
    return " ".join(text.replace("\u00a0", " ").replace("\u202f", " ").split())


class _AmountForm(forms.Form):
    amount = MoneyField(label="Amount", help_text="Your work budget for the year.")
    other = MoneyField(label="Other")
    note = forms.CharField(label="Note", required=False)


class TestMoneyInput:
    def test_with_a_currency_the_symbol_follows_the_box_and_describes_it(self) -> None:
        widget = MoneyInput()
        widget.currency = "EUR"
        with translation.override("en"):
            page = parse(widget.render("amount", "12.50", attrs={"id": "id_amount"}))
        assert page.find("span", **{"class": "input-affix"})
        suffix = page.find("span", **{"class": "input-suffix"})
        assert [s.get("id") for s in suffix] == ["id_amount_currency"]
        assert page.text_by_id["id_amount_currency"] == "€"
        (box,) = page.find("input", name="amount")
        assert box.get("aria-describedby") == "id_amount_currency"
        assert box.get("value") == "12.50"

    def test_the_symbol_joins_an_existing_description(self) -> None:
        widget = MoneyInput()
        widget.currency = "EUR"
        html = widget.render(
            "amount", None, attrs={"id": "id_amount", "aria-describedby": "id_amount_helptext"}
        )
        (box,) = parse(html).find("input", name="amount")
        assert box.get("aria-describedby") == "id_amount_helptext id_amount_currency"

    def test_the_help_text_of_a_bound_form_and_the_symbol_both_describe_the_box(self) -> None:
        form = _AmountForm()
        form.fields["amount"].widget.currency = "EUR"
        page = parse(str(form["amount"]))
        (box,) = page.find("input", name="amount")
        described = (box.get("aria-describedby") or "").split()
        assert "id_amount_currency" in described
        assert "id_amount_helptext" in described

    def test_without_a_currency_the_box_is_a_plain_text_box(self) -> None:
        html = MoneyInput(attrs={"inputmode": "decimal"}).render(
            "amount", "3", attrs={"id": "id_amount"}
        )
        page = parse(html)
        assert html.strip().startswith("<input")
        assert not page.find("span")
        (box,) = page.find("input", name="amount")
        assert box.get("type") == "text"
        assert box.get("inputmode") == "decimal"
        assert "aria-describedby" not in box

    @pytest.mark.parametrize(
        ("language", "currency", "symbol"),
        [("en", "EUR", "€"), ("fr", "EUR", "€"), ("en", "USD", "$"), ("fr", "CHF", "CHF")],
    )
    def test_the_symbol_is_the_one_of_the_language(
        self, language: str, currency: str, symbol: str
    ) -> None:
        widget = MoneyInput()
        widget.currency = currency
        with translation.override(language):
            page = parse(widget.render("amount", None, attrs={"id": "id_amount"}))
        assert plain(page.text_by_id["id_amount_currency"]) == symbol


class TestCurrencyInFields:
    def test_the_tag_sets_every_amount_box_and_nothing_else(self) -> None:
        form = _AmountForm()
        written = Template("{% load money %}{% currency_in_fields form 'EUR' %}").render(
            Context({"form": form})
        )
        assert written == ""
        assert form.fields["amount"].widget.currency == "EUR"
        assert form.fields["other"].widget.currency == "EUR"
        assert not isinstance(form.fields["note"].widget, MoneyInput)
        assert not hasattr(form.fields["note"].widget, "currency")
        page = parse(form.as_p())
        assert len(page.find("span", **{"class": "input-suffix"})) == 2
        (note,) = page.find("input", name="note")
        assert "aria-describedby" not in note

    def test_the_currency_of_one_form_does_not_reach_the_next(self) -> None:
        Template("{% load money %}{% currency_in_fields form 'EUR' %}").render(
            Context({"form": _AmountForm()})
        )
        later = _AmountForm()
        assert later.fields["amount"].widget.currency == ""
        assert not parse(later.as_p()).find("span", **{"class": "input-suffix"})

    def test_an_empty_currency_leaves_plain_boxes(self) -> None:
        form = _AmountForm()
        Template("{% load money %}{% currency_in_fields form '' %}").render(Context({"form": form}))
        assert not parse(form.as_p()).find("span", **{"class": "input-suffix"})


class TestHowCounted:
    def test_lines_make_one_paragraph_each(self) -> None:
        # Each rule stays a short string of its own in the catalogs; `lines` joins them.
        html = Template(
            '{% load help %}{% lines "One rule." "" "Two <rules>." as text %}'
            '{% include "components/how_counted.html" with text=text only %}'
        ).render(Context())
        paragraphs = parse(html).find("p", **{"class": "small"})
        assert len(paragraphs) == 2
        assert "Two &lt;rules&gt;." in html

    @pytest.mark.parametrize(
        ("language", "title"), [("en", "How it is counted"), ("fr", "Comment c'est compté")]
    )
    def test_a_closed_details_with_its_title(self, language: str, title: str) -> None:
        with translation.override(language):
            html = render_to_string("components/how_counted.html", {"text": "One.\nTwo."})
        page = parse(html)
        (details,) = page.find("details")
        assert "open" not in details
        assert "<summary>" + title + "</summary>" in html.replace("&#x27;", "'")

    def test_one_paragraph_per_line_and_no_link_without_a_page(self) -> None:
        html = render_to_string(
            "components/how_counted.html", {"text": "First rule.\n\nSecond <rule>."}
        )
        page = parse(html)
        assert len(page.find("p")) == 2
        assert "Second &lt;rule&gt;." in html
        assert not page.find("a")

    @pytest.mark.parametrize(
        ("language", "label"),
        [("en", "More in the documentation"), ("fr", "En savoir plus dans la documentation")],
    )
    def test_the_documentation_link_only_with_a_page(self, language: str, label: str) -> None:
        with translation.override(language):
            html = render_to_string(
                "components/how_counted.html",
                {"text": "A rule.", "help_url": "https://docs.example.com/budget"},
            )
        (link,) = parse(html).find("a")
        assert link.get("href") == "https://docs.example.com/budget"
        assert link.get("rel") == "help"
        assert label in html

    def test_a_summary_given_replaces_the_default_title(self) -> None:
        html = render_to_string(
            "components/how_counted.html", {"text": "A rule.", "summary": "Why this date"}
        )
        assert "<summary>Why this date</summary>" in html
        assert "How it is counted" not in html


class TestUploadHelp:
    @pytest.mark.parametrize(
        ("language", "documents", "line"),
        [
            ("en", False, "JPEG, PNG or WebP, 10.0 MB max. Location data is removed."),
            ("fr", False, "JPEG, PNG ou WebP, 10,0 Mio max. La localisation est supprimée."),
            ("en", True, "Image or document, 10.0 MB max."),
            ("fr", True, "Image ou document, 10,0 Mio max."),
        ],
    )
    def test_one_line_for_each_kind_of_field(
        self, language: str, documents: bool, line: str
    ) -> None:
        with translation.override(language):
            html = render_to_string(
                "components/upload_help.html", {"max_bytes": TEN_MB, "documents": documents}
            )
        assert len(parse(html).find("p", **{"class": "small"})) == 1
        assert plain(html.replace('<p class="small">', "").replace("</p>", "")) == line


def _amount_pages() -> list[tuple[str, Callable[[dict[str, Any]], str], tuple[str, ...]]]:
    """The eight forms that show the symbol, with the amount boxes of each."""
    return [
        ("project", lambda c: reverse("projects:create", args=[c["home"].id]), ("budget",)),
        (
            "line",
            lambda c: reverse("projects:line-create", args=[c["home"].id, c["project"].id]),
            ("planned", "paid"),
        ),
        (
            "quote",
            lambda c: reverse("projects:quote-create", args=[c["home"].id, c["project"].id]),
            ("amount",),
        ),
        ("envelope", lambda c: reverse("projects:envelope", args=[c["home"].id]), ("amount",)),
        ("article", lambda c: reverse("stock:create", args=[c["home"].id]), ("unit_price",)),
        (
            "supplier",
            lambda c: reverse("stock:supplier-create", args=[c["home"].id, c["article"].id]),
            ("last_price",),
        ),
        (
            "task",
            lambda c: reverse("tasks:create", args=[c["home"].id]),
            ("labour_budget", "material_budget"),
        ),
        (
            "done",
            lambda c: reverse(
                "tasks:occurrence-edit",
                args=[c["home"].id, c["occurrence"].task_id, c["occurrence"].id],
            ),
            ("actual_cost",),
        ),
    ]


@pytest.mark.django_db
class TestPagesShowTheSymbol:
    @pytest.mark.parametrize(
        ("url", "boxes"),
        [pytest.param(url, boxes, id=name) for name, url, boxes in _amount_pages()],
    )
    def test_every_amount_box_carries_the_symbol_of_the_home(
        self,
        signed_in: Client,
        alice: User,
        alice_home: Home,
        living_room_project: Project,
        article: Article,
        url: Callable[[dict[str, Any]], str],
        boxes: tuple[str, ...],
    ) -> None:
        task = task_services.create_task(alice, alice_home, title="Bleed the radiators")
        occurrence = Occurrence.objects.get(task=task, status="planned")
        task_services.complete(alice, occurrence, on=task_services.today())
        context = {
            "home": alice_home,
            "project": living_room_project,
            "article": article,
            "occurrence": occurrence,
        }
        response = signed_in.get(url(context), HTTP_ACCEPT_LANGUAGE="en")
        assert response.status_code == 200
        page = parse(response.content.decode())
        for name in boxes:
            (box,) = page.find("input", name=name)
            suffix = f"{box.get('id')}_currency"
            assert suffix in (box.get("aria-describedby") or "").split(), name
            assert page.text_by_id.get(suffix) == "€", name

    def test_a_home_in_another_currency_shows_its_own_symbol(
        self, signed_in: Client, alice_home: Home
    ) -> None:
        alice_home.currency = "USD"
        alice_home.save(update_fields=["currency"])
        response = signed_in.get(
            reverse("projects:envelope", args=[alice_home.id]), HTTP_ACCEPT_LANGUAGE="en"
        )
        page = parse(response.content.decode())
        assert page.text_by_id.get("id_amount_currency") == "$"

    def test_the_project_budget_rule_is_folded(
        self, signed_in: Client, alice_home: Home, living_room_project: Project
    ) -> None:
        response = signed_in.get(
            reverse("projects:detail", args=[alice_home.id, living_room_project.id]),
            HTTP_ACCEPT_LANGUAGE="en",
        )
        page = parse(response.content.decode())
        (details,) = page.find("details", **{"class": "help-details"})
        assert "open" not in details

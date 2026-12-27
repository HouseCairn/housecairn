"""Browser checks of the two ways to lose something silently (`.github/workflows/ui.yml`).

Needs an instance with the demo home in English for `feedback@example.com` (`load_demo_data`),
the one of `upkeep_feedback_checks.py`:

    python tests/e2e/request_failure_checks.py --base http://localhost:8007

- `failures`: on Today, Done with the network cut, a server error (500), a refusal (403, the CSRF
  token), no answer in time, and a session that ended says in a live region what happened: "Not
  saved" only after a refusal or an ended session, and to reload to see whether it was saved
  when the server may have acted (a cut connection, a 5xx, no answer, or the answer lost after
  the work was done: 502, 504, 500, reset; a second try then does nothing twice), without
  swapping anything into the row, gives the
  button back, never stacks a second message on a second try and keeps the Undo banner of a
  previous action; the message hides no button at 320, 360, 375 and 1280 px in French; the
  next try that succeeds clears it. Without script Done still posts.
- `leaving`: a creation form (task, room) that was filled in asks before a link or a reload takes
  it away; the question is the browser's own `confirm`, so that it also works on iOS, where
  `beforeunload` is not reliable. It asks nothing of an intact form, of a form that was sent,
  of a sheet that saves itself, or of an explicit Cancel; a form shown again with errors asks.
  Nothing is stored. Without script nothing asks and the form posts.
"""

import argparse
import contextlib
import re
import sys
from collections.abc import Callable

from playwright.sync_api import Browser, Dialog, Page, Route, expect, sync_playwright
from playwright.sync_api import Error as PlaywrightError

EMAIL = "feedback@example.com"
PASSWORD = "correct-horse-battery-staple"
failures: list[str] = []

# What would be hidden if the message covered a control: the visible links and buttons of the
# page, outside the bars that stand under the region.
HIDDEN_BY_MESSAGE = """(() => {
  const region = document.querySelector('#undo-region').getBoundingClientRect();
  const covered = [];
  const controls = 'main a[href], main button, main input, main select, main summary';
  for (const el of document.querySelectorAll(controls)) {
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height) continue;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none') continue;
    const across = box.left < region.right && box.right > region.left;
    const down = box.top < region.bottom && box.bottom > region.top;
    if (across && down) {
      const name = el.innerText || el.getAttribute('aria-label') || el.tagName;
      covered.push(name.trim().slice(0, 30));
    }
  }
  return covered;
})()"""


# True once the page keeps the room the message takes (static/js/undo-region.js).
SETTLED = (
    "document.documentElement.style.getPropertyValue('--hc-undo-height') === "
    "document.querySelector('#undo-region').offsetHeight + 'px'"
)


def check(condition: bool, message: str) -> None:
    print(("ok   " if condition else "FAIL ") + message)  # noqa: T201
    if not condition:
        failures.append(message)


def sign_in(page: Page, base: str) -> None:
    page.goto(f"{base}/accounts/login/")
    page.fill("input[name=login]", EMAIL)
    page.fill("input[name=password]", PASSWORD)
    page.click("form button[type=submit]")
    page.wait_for_url(re.compile(r".*/(h/|today|$).*"))


def today(page: Page, base: str) -> str:
    page.goto(f"{base}/rooms/")
    match = re.search(r"/h/[0-9a-f-]+/", page.url)
    assert match, page.url
    url = f"{base}{match.group(0)}today/"
    page.goto(url)
    page.wait_for_load_state("load")
    return url


def message(page: Page) -> str:
    return str(page.locator("#undo-region [data-request-error]").first.inner_text()).strip()


def put_back(page: Page) -> None:
    """Undo the Done just made, so that the demo home keeps its rows for the next case."""
    page.locator("#undo-region button", has_text="Undo").click()
    expect(page.locator("#undo-region")).not_to_contain_text("Done: ", timeout=5000)


def tries(page: Page, label: str, wait: int = 1500) -> None:
    """Press the first Done again: the message of the first try goes, one stands in its place."""
    page.locator(".task-row form button.check").first.click()
    page.wait_for_timeout(wait)
    count = page.locator("#undo-region [data-request-error]").count()
    check(count == 1, f"{label}: a second try leaves one message, not {count}")


def failing(browser: Browser, base: str) -> None:
    # Only a refusal before any action may say "Not saved": after a cut connection or a 5xx the
    # server may have done the work, and the message says to reload to see whether it was saved.
    cases = [
        (
            "network cut",
            lambda route: route.abort("connectionfailed"),
            "Could not reach the server. Reload the page to see whether it was saved.",
            False,
        ),
        (
            "server error",
            lambda route: route.fulfill(status=500, body="<h1>Boom</h1>", content_type="text/html"),
            "Server error. Reload the page to see whether it was saved.",
            False,
        ),
        (
            "refused (CSRF)",
            lambda route: route.fulfill(status=403, body="<h1>CSRF</h1>", content_type="text/html"),
            "Not saved. Reload the page, then try again.",
            True,
        ),
    ]
    for label, handler, expected, refused in cases:
        context = browser.new_context(viewport={"width": 390, "height": 900}, locale="en-GB")
        page = context.new_page()
        sign_in(page, base)
        today(page, base)
        row = page.locator(".task-row").first
        before = row.inner_text()
        done = page.locator(".task-row form button.check").first
        page.route("**/complete/", handler)
        done.click()
        expect(page.locator("#undo-region [data-request-error]")).to_have_count(1, timeout=5000)
        shown = message(page)
        check(shown == expected, f"{label}: the message is {shown!r}")
        check(
            ("not saved" in shown.lower()) == refused,
            f"{label}: says that nothing was saved only after a refusal: {shown!r}",
        )
        alert = page.locator("#undo-region [data-request-error]").first
        check(alert.get_attribute("role") == "alert", f"{label}: announced as an alert")
        check(
            page.locator("#undo-region").get_attribute("aria-live") == "polite",
            f"{label}: in the live region",
        )
        check(row.inner_text() == before, f"{label}: the row is as it was")
        check(done.is_enabled(), f"{label}: the button is usable again")
        # The button was off while the request ran: the focus goes back to it, just after.
        expect(page.locator(".task-row form button.check").first).to_be_focused(timeout=3000)
        check(True, f"{label}: the focus is back on the button")
        tries(page, label)
        # The server is back: the same gesture works, and the message goes with it.
        page.unroute("**/complete/")  # the stub never reached the server: nothing was done
        page.locator(".task-row form button.check").first.click()
        expect(page.locator("#undo-region .undo-banner").first).to_contain_text(
            "Done: ", timeout=5000
        )
        check(
            page.locator("#undo-region [data-request-error]").count() == 0,
            f"{label}: a success clears the message",
        )
        put_back(page)
        context.close()


def timeout(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 900}, locale="en-GB")
    page = context.new_page()
    sign_in(page, base)
    today(page, base)
    page.evaluate("htmx.config.timeout = 1000")
    page.route("**/complete/", lambda route: None)  # never answered
    page.locator(".task-row form button.check").first.click()
    expect(page.locator("#undo-region [data-request-error]")).to_have_count(1, timeout=8000)
    shown = message(page)
    check(
        "saved" in shown.lower() and "not saved" not in shown.lower(),
        f"timeout: may have been saved: {shown!r}",
    )
    check(
        page.locator(".task-row form button.check").first.is_enabled(),
        "timeout: the button is usable again",
    )
    context.close()


def session(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 900}, locale="en-GB")
    page = context.new_page()
    sign_in(page, base)
    today(page, base)
    row = page.locator(".task-row").first
    before = row.inner_text()
    context.clear_cookies(name="sessionid")
    page.locator(".task-row form button.check").first.click()
    expect(page.locator("#undo-region [data-request-error]")).to_have_count(1, timeout=5000)
    shown = message(page)
    check("session" in shown.lower() and "not saved" in shown.lower(), f"session: said: {shown!r}")
    check(row.inner_text() == before, "session: the sign-in page is not swapped into the row")
    context.close()


def keeps_undo(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 900}, locale="en-GB")
    page = context.new_page()
    sign_in(page, base)
    today(page, base)
    page.locator(".task-row form button.check").first.click()
    expect(page.locator("#undo-region .undo-banner").first).to_contain_text("Done: ", timeout=5000)
    page.route("**/complete/", lambda route: route.abort("connectionfailed"))
    page.locator(".task-row form button.check").first.click()
    expect(page.locator("#undo-region [data-request-error]")).to_have_count(1, timeout=5000)
    undo = page.locator("#undo-region button", has_text="Undo")
    check(undo.count() == 1 and undo.is_visible(), "the banner of the first action keeps its Undo")
    page.unroute("**/complete/")
    put_back(page)
    context.close()


def covers_nothing(browser: Browser, base: str) -> None:
    """The longest text, in French, at the widths of the design guide: no control is under it."""
    for width in (320, 360, 375, 1280):
        context = browser.new_context(viewport={"width": width, "height": 700}, locale="fr-FR")
        page = context.new_page()
        sign_in(page, base)
        today(page, base)
        context.clear_cookies(name="sessionid")
        page.locator(".task-row form button.check").first.click()
        expect(page.locator("#undo-region [data-request-error]")).to_have_count(1, timeout=5000)
        # The button takes the focus back after 50 ms (static/js/request-errors.js) and the browser
        # scrolls it into view: let that happen before scrolling to the end of the page.
        page.wait_for_timeout(200)
        # The room kept at the end of the page follows the message by a measure taken a frame
        # later: scroll to the end once it matches, or the page ends earlier than it will.
        for _ in range(30):
            if page.evaluate(SETTLED):
                break
            page.wait_for_timeout(100)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(300)
        shown = message(page)
        # A French word: "session" alone is also English, and passes on an uncompiled catalog.
        check(
            "enregistré" in shown and "session" in shown.lower(),
            f"{width} px: the long message in French: {shown!r}",
        )
        covered = page.evaluate(HIDDEN_BY_MESSAGE)
        check(
            covered == [],
            f"{width} px: the message covers no control at the end of the page {covered}",
        )
        scroll = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check(scroll <= 0, f"{width} px: no sideways scroll ({scroll})")
        context.close()


def without_script(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 900}, java_script_enabled=False)
    page = context.new_page()
    sign_in(page, base)
    today(page, base)
    check(page.locator("#undo-region [data-request-error]").count() == 0, "no script: no message")
    page.locator(".task-row form button.check").first.click()
    page.wait_for_load_state("load")
    check(
        page.locator("#undo-region .undo-banner").count() == 1,
        "no script: Done posts and the banner shows",
    )
    page.locator("#undo-region button", has_text="Undo").click()
    page.wait_for_load_state("load")
    context.close()


QUESTION = "You have unsaved changes. Leave this page and lose them?"


class Asked:
    """The dialogs of a page, answered as told: `accept` is what the person presses."""

    def __init__(self, page: Page) -> None:
        self.seen: list[tuple[str, str]] = []
        self.accept = False
        page.on("dialog", self._on)

    def _on(self, dialog: Dialog) -> None:
        self.seen.append((dialog.type, dialog.message))
        dialog.accept() if self.accept else dialog.dismiss()

    def reset(self, accept: bool = False) -> None:
        self.seen = []
        self.accept = accept


def _to_rooms(page: Page) -> None:
    page.locator("nav a").nth(1).click()
    page.wait_for_load_state("load")


def leaving(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 900}, locale="en-GB")
    page = context.new_page()
    asked = Asked(page)
    sign_in(page, base)
    home = today(page, base).removesuffix("today/")
    creation = f"{home}tasks/new/?next={home}"

    def open_form(url: str) -> None:
        asked.reset(accept=True)  # leaving whatever was typed on the page before
        page.goto(url)
        page.wait_for_load_state("load")
        page.wait_for_timeout(300)  # the script remembers the form once the page is ready
        asked.reset()

    open_form(creation)
    _to_rooms(page)
    check(
        asked.seen == [] and "/rooms/" in page.url,
        f"intact form: a link leaves, asks nothing {asked.seen}",
    )

    open_form(creation)
    page.fill("#id_title", "A task never sent")
    page.locator("nav a").nth(1).click()
    page.wait_for_timeout(300)
    check(asked.seen == [("confirm", QUESTION)], f"typed task, link: the question {asked.seen}")
    check("/tasks/new/" in page.url, "typed task, link, stay: still on the form")
    check(
        page.input_value("#id_title") == "A task never sent",
        "typed task, stay: what was typed is there",
    )
    asked.reset(accept=True)
    _to_rooms(page)
    check(
        "/rooms/" in page.url and len(asked.seen) == 1,
        "typed task, leave: the link goes on, asked once",
    )

    open_form(creation)
    page.click("#id_title")  # a reload asks only a page the person has used
    page.fill("#id_title", "A task never sent")
    with contextlib.suppress(PlaywrightError):  # held back by the question: that is the answer
        page.reload(timeout=3000)
    check(asked.seen == [("beforeunload", "")], f"typed task, reload: beforeunload {asked.seen}")

    open_form(creation)
    page.fill("#id_title", "A task sent")
    page.locator("form [type=submit]:not(.visually-hidden)").first.click()
    page.wait_for_load_state("load")
    check(
        asked.seen == [] and "/tasks/new/" not in page.url,
        f"sent form: leaves without asking {asked.seen}",
    )

    open_form(creation)
    page.evaluate("document.querySelector('form[data-task-form]').noValidate = true")
    page.fill("#id_title", "")
    page.locator("form [type=submit]:not(.visually-hidden)").first.click()
    page.wait_for_load_state("load")
    page.wait_for_timeout(300)
    asked.reset()
    check(page.locator("[data-form-errors]").count() == 1, "refused form: the errors are shown")
    page.locator("nav a").nth(1).click()
    page.wait_for_timeout(300)
    check(
        len(asked.seen) == 1, f"refused form, link: asks, what was typed is only there {asked.seen}"
    )

    open_form(f"{home}rooms/new/?next={home}rooms/")
    page.fill("#id_name", "A room never sent")
    page.locator("nav a").nth(1).click()
    page.wait_for_timeout(300)
    check(len(asked.seen) == 1, f"typed room, link: the question {asked.seen}")

    open_form(f"{home}items/")
    page.locator("[data-item-list] a", has_text="Espresso machine").click()
    page.locator("summary", has_text="More actions").click()  # the fold of the item
    page.locator("a", has_text="Edit the item").click()
    page.wait_for_url(re.compile(r".*/edit/.*"))
    page.wait_for_load_state("load")
    page.wait_for_timeout(300)
    asked.reset()
    page.fill("#id_serial_number", "SN-LEAVE-1")
    expect(page.locator("#autosave-status")).to_have_text("Saved", timeout=5000)
    _to_rooms(page)
    check(asked.seen == [], f"sheet that saves itself: a link leaves without asking {asked.seen}")

    open_form(f"{home}today/")
    page.locator("a", has_text="Report a problem").first.click()
    page.wait_for_load_state("load")
    page.wait_for_timeout(300)
    asked.reset()
    field = page.locator("main form textarea, main form input[type=text]").first
    field.fill("A problem never sent")
    page.locator("a[data-discard]").first.click()
    page.wait_for_load_state("load")
    check(asked.seen == [], f"explicit Cancel: leaves without asking {asked.seen}")
    context.close()

    context = browser.new_context(viewport={"width": 390, "height": 900}, java_script_enabled=False)
    page = context.new_page()
    asked = Asked(page)
    sign_in(page, base)
    page.goto(creation)
    page.fill("#id_title", "A task sent without script")
    page.locator("nav a").nth(1).click()
    page.wait_for_load_state("load")
    check(asked.seen == [] and "/rooms/" in page.url, "no script: nothing asks, the link leaves")
    context.close()


def _reach_then_lose(status: int | None) -> Callable[[Route], None]:
    """The request reaches the server and is done there; the answer is lost on the way back."""

    def handler(route: Route) -> None:
        route.fetch()
        if status is None:
            route.abort("connectionreset")
        else:
            route.fulfill(status=status, body="<h1>Gateway</h1>", content_type="text/html")

    return handler


def acted_then_lost(browser: Browser, base: str) -> None:
    """The server did the work and the answer never came back (a 500 raised while the row is
    rendered, a 502 or 504 of a proxy, a connection reset): the message must not say that nothing
    was saved, and a second try must not do it twice."""
    cases = [
        ("502 after the work", 502),
        ("504 after the work", 504),
        ("500 after the work", 500),
        ("connection reset after the work", None),
    ]
    for label, status in cases:
        context = browser.new_context(viewport={"width": 390, "height": 900}, locale="en-GB")
        page = context.new_page()
        sign_in(page, base)
        today(page, base)
        rows = page.locator(".task-row").count()
        page.route("**/complete/", _reach_then_lose(status))
        page.locator(".task-row form button.check").first.click()
        expect(page.locator("#undo-region [data-request-error]")).to_have_count(1, timeout=5000)
        shown = message(page)
        check(
            "not saved" not in shown.lower() and "reload" in shown.lower(),
            f"{label}: does not say that nothing was saved: {shown!r}",
        )
        # The row is still there (nothing was swapped), but the server did close the occurrence.
        page.unroute("**/complete/")
        page.locator(".task-row form button.check").first.click()
        page.wait_for_timeout(1500)
        page.reload()
        page.wait_for_load_state("load")
        after = page.locator(".task-row").count()
        check(
            after == rows - 1,
            f"{label}: reloading shows it was saved, and a second try did nothing twice "
            f"({rows} rows, {after} after)",
        )
        context.close()


def _all(browser: Browser, base: str) -> None:
    failing(browser, base)
    timeout(browser, base)
    session(browser, base)
    keeps_undo(browser, base)
    covers_nothing(browser, base)
    without_script(browser, base)
    acted_then_lost(browser, base)  # last: each case really closes one occurrence


CHECKS = {"failures": _all, "leaving": leaving}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("checks", nargs="*", default=list(CHECKS))
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for name in args.checks:
            CHECKS[name](browser, args.base.rstrip("/"))
        browser.close()
    if failures:
        sys.exit(f"{len(failures)} check(s) failed")


if __name__ == "__main__":
    main()

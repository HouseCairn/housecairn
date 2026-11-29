"""Every audit action of the code is in docs/security/logging.md, and nothing else is.

The actions are read from the registry the application uses to word its entries
(`housecairn.audit.labels`: `LABELS` for the entries written one by one, `COUNTED` for the
ones that count what happened in an hour). The page is read as it is: the first column of the
table under "Audit actions". An action in the code and not on the page fails here, and so
does an action on the page that no longer exists.
"""

import re
from pathlib import Path

from housecairn.audit import labels

PAGE = Path(__file__).resolve().parents[1] / "docs" / "security" / "logging.md"
HEADING = "### Audit actions"
ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|")


def registry() -> set[str]:
    """The action codes of the code. A key with a `+` is the longer sentence of a sign-in with
    a second factor (`signin.password+mfa`), chosen from the `kind` of the same action."""
    return {code for code in (*labels.LABELS, *labels.COUNTED) if "+" not in code}


def documented() -> list[str]:
    """The codes of the first column of the table that follows the heading."""
    lines = PAGE.read_text(encoding="utf-8").splitlines()
    start = lines.index(HEADING)
    found: list[str] = []
    for line in lines[start + 1 :]:
        if line.startswith("#"):
            break
        match = ROW.match(line)
        if match:
            found.append(match.group(1))
    return found


def test_the_page_lists_actions() -> None:
    assert len(documented()) > 50  # a heading renamed or a table broken would pass otherwise


def test_every_action_of_the_code_is_on_the_page() -> None:
    missing = sorted(registry() - set(documented()))
    assert not missing, f"Actions of the audit log missing from docs/security/logging.md: {missing}"


def test_the_page_names_no_action_that_does_not_exist() -> None:
    unknown = sorted(set(documented()) - registry())
    assert not unknown, f"docs/security/logging.md lists actions the code does not have: {unknown}"


def test_each_action_is_listed_once() -> None:
    codes = documented()
    repeated = sorted({code for code in codes if codes.count(code) > 1})
    assert not repeated, f"Listed more than once in docs/security/logging.md: {repeated}"

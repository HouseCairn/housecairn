"""Every variable the application reads is documented in docs/administration/variables.md.

The reads are found in the syntax tree of src/housecairn: environ.Env calls, os.environ,
the helpers of the entrypoint, the parameters of the registry of instance settings and the
declarations of Setting. A variable read by the code and absent from the page fails here.
The check goes one way only: a name the page lists but the code no longer reads is not an
error (the page also lists values, such as `UTC`, and the image's settings).
"""

import ast
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "src" / "housecairn"
PAGE = REPO / "docs" / "administration" / "variables.md"
RATE_LIMITS = REPO / "docs" / "administration" / "rate-limits.md"
NAME = re.compile(r"^[A-Z][A-Z0-9_]*[A-Z0-9]$")
ENV_METHODS = {"str", "bool", "int", "float", "list", "db_url", "db", "cache", "url", "json"}
ENVIRON_METHODS = {"get", "setdefault", "pop", "getenv"}
# Read by the entrypoint's helpers, the registry and the session settings, all with the name first.
NAME_FIRST_HELPERS = {"env_int", "env_bool", "env_str", "boolean_variable", "days_variable"}
# Declarations of settings: the variable is the second argument.
NAME_SECOND_HELPERS = {"Setting", "_rate"}
# Rate limits: one variable each, all documented in rate-limits.md (`HOUSECAIRN_RATELIMIT_*`).
WILDCARD_PREFIX = "HOUSECAIRN_RATELIMIT_"
# Not settings: the entrypoint writes this marker into the environment of the process itself,
# to tell a generated secret key from one the operator gave. Nothing outside the process sets it.
NOT_SETTINGS = {"HOUSECAIRN_SECRET_KEY_GENERATED"}


def _name(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and NAME.match(node.value):
        return node.value
    return None


def _call_name(func: ast.AST) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _is_environ(value: ast.AST) -> bool:
    if isinstance(value, ast.Attribute):
        return value.attr == "environ"
    return isinstance(value, ast.Name) and value.id == "os"


def _read_argument(call: ast.Call) -> ast.AST | None:
    """The argument that names the variable, when the call reads one; None otherwise."""
    func = call.func
    if (
        isinstance(func, ast.Attribute)
        and isinstance(func.value, ast.Name)
        and func.value.id == "env"
    ):
        return call.args[0] if func.attr in ENV_METHODS and call.args else None
    if isinstance(func, ast.Attribute) and func.attr in ENVIRON_METHODS and _is_environ(func.value):
        return call.args[0] if call.args else None
    name = _call_name(func)
    if name in NAME_FIRST_HELPERS and call.args:
        return call.args[0]
    if name in NAME_SECOND_HELPERS and len(call.args) >= 2:
        return call.args[1]
    return None


def _reads(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            argument = _read_argument(node)
        elif (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr == "environ"
        ):
            argument = node.slice
        else:
            continue
        name = _name(argument)
        if name is not None:
            found.add(name)
    return found


def read_variables() -> set[str]:
    names: set[str] = set()
    for path in SOURCE.rglob("*.py"):
        names |= _reads(ast.parse(path.read_text(encoding="utf-8"), str(path)))
    return names


def documented() -> set[str]:
    """Upper-case names in backticks on the page, with or without a `=value` after them."""
    text = PAGE.read_text(encoding="utf-8")
    names = set(re.findall(r"`([A-Z][A-Z0-9_]*[A-Z0-9])(?:=[^`]*)?`", text))
    rate_limits = RATE_LIMITS.read_text(encoding="utf-8")
    names |= set(re.findall(r"`(HOUSECAIRN_RATELIMIT_[A-Z_]+)`", rate_limits))
    return names


def test_the_reads_are_found() -> None:
    """The detector sees the reads of each kind, so that an empty result cannot pass."""
    names = read_variables()
    assert {
        "SECURE_SSL_REDIRECT",  # env.bool
        "HOUSECAIRN_SESSION_IDLE_DAYS",  # days_variable
        "HOUSECAIRN_MOBILE_REFRESH_MAX_DAYS",  # days_variable, outside the sessions
        "HOUSECAIRN_PORT",  # env_int in the entrypoint
        "HOUSECAIRN_SITE_URL",  # Setting declaration
        "HOUSECAIRN_RATELIMIT_LOGIN",  # _rate declaration
        "HOUSECAIRN_DEMO",  # boolean_variable
    } <= names


def test_every_variable_the_code_reads_is_documented() -> None:
    missing = {
        name
        for name in read_variables() - documented() - NOT_SETTINGS
        if not name.startswith(WILDCARD_PREFIX)
    }
    assert missing == set(), f"variables read by the code and absent from {PAGE.name}: {missing}"

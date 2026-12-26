"""When a property diagnostic runs out, from the rules of the library (docs/adr/0109).

The rules (how long a diagnostic is valid, which official page says so, the day it was read)
are the templates `diag-dpe`, `diag-electricity` and `diag-gas` of `tasks/task_templates.yaml`
(docs/adr/0105): one source, so a rule that is corrected is corrected for the task that renews
the diagnostic and for the date this module works out. They are the rules of France; a
diagnostic of another kind has no date.
"""

import datetime
from typing import Any

from dateutil.relativedelta import relativedelta
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from housecairn.audit import services as audit
from housecairn.homes import services
from housecairn.homes.models import Diagnostic, DiagnosticKind, Home
from housecairn.tasks import task_templates

# Kind of diagnostic -> the template of the library that holds its rule.
RULES = {
    DiagnosticKind.DPE: "diag-dpe",
    DiagnosticKind.ELECTRICITY: "diag-electricity",
    DiagnosticKind.GAS: "diag-gas",
}

# The days before the end of its validity from which a diagnostic is said to run out soon, and
# when the reminder task falls.
SOON_DAYS = 90
REMIND_DAYS = 60

DPE_CLASSES = ("A", "B", "C", "D", "E", "F", "G")

VALID, SOON, EXPIRED = "valid", "soon", "expired"

# Art. D126-19 of the CCH (decree 2020-1610): a DPE made from 2013 to 30 June 2021 is not valid
# for ten years but up to a date set by law, whichever comes first. A DPE made on or after
# 1 July 2021 is valid ten years.
DPE_LIMITS = (
    (datetime.date(2013, 1, 1), datetime.date(2017, 12, 31), datetime.date(2022, 12, 31)),
    (datetime.date(2018, 1, 1), datetime.date(2021, 6, 30), datetime.date(2024, 12, 31)),
)


def rule(kind: str) -> task_templates.Template | None:
    """The template that holds the rule of a kind of diagnostic; None for one without a date."""
    template_id = RULES.get(DiagnosticKind(kind)) if kind in DiagnosticKind.values else None
    return task_templates.library().get(template_id) if template_id else None


def expires_on(diagnostic: Diagnostic) -> datetime.date | None:
    """The last day a diagnostic is valid, or None when its kind has no rule.

    A DPE made before 1 July 2021 ends at the limit of French law when that comes first.
    """
    template = rule(diagnostic.kind)
    if template is None:
        return None
    steps = {
        "year": relativedelta(years=template.interval),
        "month": relativedelta(months=template.interval),
    }
    end = diagnostic.done_on + steps[template.unit]
    if diagnostic.kind == DiagnosticKind.DPE:
        for first, last, limit in DPE_LIMITS:
            if first <= diagnostic.done_on <= last:
                end = min(end, limit)
    return end


def state(diagnostic: Diagnostic, today: datetime.date) -> str | None:
    """`valid`, `soon` (within 90 days of its end) or `expired`; None without a date."""
    end = expires_on(diagnostic)
    if end is None:
        return None
    if end < today:
        return EXPIRED
    return SOON if (end - today).days <= SOON_DAYS else VALID


def reminder_day(diagnostic: Diagnostic, today: datetime.date) -> datetime.date | None:
    """The day of the reminder task: 60 days before the end, today at the earliest."""
    end = expires_on(diagnostic)
    if end is None:
        return None
    return max(end - datetime.timedelta(days=REMIND_DAYS), today)


def rows_of(home: Home, today: datetime.date) -> list[dict[str, object]]:
    """The diagnostics of the home, newest first, each with its end and its state.

    Only the newest diagnostic of a kind says when it runs out: an older one was renewed.
    """
    seen: set[str] = set()
    rows: list[dict[str, object]] = []
    for diagnostic in Diagnostic.objects.filter(home=home):
        newest = diagnostic.kind == DiagnosticKind.OTHER or diagnostic.kind not in seen
        seen.add(diagnostic.kind)
        rows.append(
            {
                "diagnostic": diagnostic,
                "expires_on": expires_on(diagnostic) if newest else None,
                "state": state(diagnostic, today) if newest else None,
            }
        )
    return rows


# ---------- writing ----------


def _check(kind: str, title: str, result: str, done_on: datetime.date, today: datetime.date) -> str:
    """The rules of a diagnostic, as a `ValidationError` by field; the result, cleaned."""
    errors: dict[str, str] = {}
    if kind == DiagnosticKind.OTHER and not title.strip():
        errors["title"] = _("Say what this diagnostic is.")
    if done_on > today:
        errors["done_on"] = _("The date cannot be in the future.")
    result = result.strip()
    if kind == DiagnosticKind.DPE and result:
        result = result.upper()
        if result not in DPE_CLASSES:
            errors["result"] = _("The class of a DPE is a letter from A to G.")
    if errors:
        raise ValidationError(errors)
    return result


def _remind(actor: Any, diagnostic: Diagnostic, today: datetime.date) -> None:
    """A task that comes back with the diagnostic: the library's own task, due 60 days before."""
    from housecairn.tasks import services as task_services  # imported late: tasks import homes

    template = rule(diagnostic.kind)
    day = reminder_day(diagnostic, today)
    if template is None or day is None:
        raise ValidationError({"remind": _("This diagnostic has no date to remind of.")})
    task_services.create_task(actor, diagnostic.home, due_on=day, **template.task_fields())


@transaction.atomic
def create_diagnostic(
    actor: Any,
    home: Home,
    *,
    kind: str,
    done_on: datetime.date,
    title: str = "",
    result: str = "",
    remind: bool = False,
) -> Diagnostic:
    if not services.can_write(actor, home):
        raise PermissionDenied
    from housecairn.tasks import services as task_services  # imported late: tasks import homes

    today = task_services.today()
    result = _check(kind, title, result, done_on, today)
    diagnostic = Diagnostic(
        home=home,
        kind=kind,
        done_on=done_on,
        title=title.strip() if kind == DiagnosticKind.OTHER else "",
        result=result,
    )
    diagnostic.full_clean()
    diagnostic.save()
    if remind:
        _remind(actor, diagnostic, today)
    audit.record_object("diagnostic.created", actor=actor, home_id=home.id, title=str(diagnostic))
    return diagnostic


@transaction.atomic
def update_diagnostic(actor: Any, diagnostic: Diagnostic, **changes: Any) -> Diagnostic:
    if not services.can_write(actor, diagnostic.home):
        raise PermissionDenied
    from housecairn.tasks import services as task_services  # imported late: tasks import homes

    allowed = {"kind", "done_on", "title", "result", "remind"}
    unknown = set(changes) - allowed
    if unknown:
        raise ValueError(f"Cannot change: {', '.join(sorted(unknown))}")
    remind = bool(changes.pop("remind", False))
    for field, value in changes.items():
        setattr(diagnostic, field, value)
    today = task_services.today()
    diagnostic.result = _check(
        diagnostic.kind, diagnostic.title, diagnostic.result, diagnostic.done_on, today
    )
    if diagnostic.kind != DiagnosticKind.OTHER:
        diagnostic.title = ""
    diagnostic.full_clean()
    diagnostic.save()
    if remind:
        _remind(actor, diagnostic, today)
    audit.record_object(
        "diagnostic.updated",
        actor=actor,
        home_id=diagnostic.home_id,
        title=str(diagnostic),
        fields=sorted(changes),
    )
    return diagnostic


@transaction.atomic
def delete_diagnostic(actor: Any, diagnostic: Diagnostic) -> None:
    if not services.can_write(actor, diagnostic.home):
        raise PermissionDenied
    diagnostic.soft_delete()
    audit.record_object(
        "diagnostic.deleted", actor=actor, home_id=diagnostic.home_id, title=str(diagnostic)
    )

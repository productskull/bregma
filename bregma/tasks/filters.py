"""Which tasks a list holds. The same rules as the page (`ui/src/tasks/logic.ts`)."""

import datetime as dt
from dataclasses import dataclass, field

from .model import LIFT_DAYS, Task

FOCUS = ("today", "week", "triage", "waiting")
DUE = ("overdue", "today", "7days", "later", "none")


@dataclass
class Filters:
    """Several values of one filter mean or, different filters mean and. "" means "has none"."""

    focus: str | None = None
    status: list[str] = field(default_factory=list)
    priority: list[str] = field(default_factory=list)
    project: list[str] = field(default_factory=list)
    person: list[str] = field(default_factory=list)
    due: list[str] = field(default_factory=list)
    tag: list[str] = field(default_factory=list)


def week_end(today: dt.date) -> dt.date:
    """The Sunday that ends the week of `today`."""
    return today + dt.timedelta(days=6 - today.weekday())


def due_is(task: Task, wanted: str, today: dt.date) -> bool:
    if task.due is None or wanted == "none":
        return task.due is None and wanted == "none"
    days = (dt.date.fromisoformat(task.due) - today).days
    return {
        "overdue": days < 0,
        "today": days == 0,
        "7days": 0 <= days <= LIFT_DAYS,
        "later": days > LIFT_DAYS,
    }[wanted]


def in_focus(task: Task, focus: str | None, today: dt.date) -> bool:
    if focus is None:
        return True
    if focus == "triage":
        return task.shown_priority == "untriaged"
    if focus == "waiting":
        return task.status == "waiting"
    critical = task.shown_priority == "critical"
    due = dt.date.fromisoformat(task.when) if task.when else None
    if focus == "today":
        return critical or task.status == "in-progress" or (due is not None and due <= today)
    if task.status == "waiting":  # belongs to this week by its date, whatever its priority
        return critical or (due is not None and due <= week_end(today))
    return critical or task.shown_priority == "prioritized" or task.status == "in-progress"


def _one_of(wanted: list[str], values: list[str]) -> bool:
    if not wanted:
        return True
    have = {v.casefold() for v in values} or {""}
    return any(w.casefold() in have for w in wanted)


def matches(task: Task, filters: Filters, today: dt.date) -> bool:
    asked = filters.focus == "triage" or "untriaged" in filters.priority or any(filters.tag)
    if task.shown_priority == "untriaged" and not asked:
        return False
    return (
        in_focus(task, filters.focus, today)
        and (not filters.status or task.status in filters.status)
        and (not filters.priority or task.shown_priority in filters.priority)
        and _one_of(filters.project, [task.project] if task.project else [])
        and _one_of(filters.person, task.assignee)
        and _one_of(filters.tag, task.tags)
        and (not filters.due or any(due_is(task, wanted, today) for wanted in filters.due))
    )

"""The numbers of the Tasks overview."""

import datetime as dt
from pathlib import Path

from .model import LIFT_DAYS
from .store import TaskStore

BUCKETS = ("overdue", "today", "week", "later", "none")


def _bucket(due: str | None, today: dt.date) -> str:
    if due is None:
        return "none"
    days = (dt.date.fromisoformat(due) - today).days
    if days < 0:
        return "overdue"
    if days == 0:
        return "today"
    return "week" if days <= LIFT_DAYS else "later"


def counts(tasks: list, today: dt.date) -> dict:
    """Untriaged tasks are counted on their own and left out of every other number."""
    triaged = [t for t in tasks if t.priority != "untriaged"]
    due = dict.fromkeys(BUCKETS, 0)
    for task in triaged:
        due[_bucket(task.due, today)] += 1
    return {
        "today": today.isoformat(),
        "open": len(triaged),
        "overdue": due["overdue"],
        "due_soon": due["today"] + due["week"],
        "waiting": sum(t.status == "waiting" for t in triaged),
        "untriaged": len(tasks) - len(triaged),
        "due": due,
        "bad_dates": sum(t.due_raw is not None for t in triaged),
    }


def summary(root: Path, settings, today: dt.date) -> dict:
    store = TaskStore(root, settings, today)
    numbers = counts(store.open(), today)
    return {**numbers, "unreadable": store.unreadable}

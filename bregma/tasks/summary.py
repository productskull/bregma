"""The numbers of the Tasks overview."""

import datetime as dt
from pathlib import Path

from .filters import due_is
from .model import BUCKETS
from .store import TaskStore


def counts(tasks: list, today: dt.date) -> dict:
    """Untriaged tasks are counted on their own and left out of every other number."""
    triaged = [t for t in tasks if t.priority != "untriaged"]
    due = dict.fromkeys(BUCKETS, 0)
    for task in triaged:
        due[task.bucket(today)] += 1
    return {
        "today": today.isoformat(),
        "open": len(triaged),
        "overdue": due["overdue"],
        "due_soon": sum(due_is(t, "7days", today) for t in triaged),
        "waiting": sum(t.status == "waiting" for t in triaged),
        "untriaged": len(tasks) - len(triaged),
        "due": due,
        "bad_dates": sum(t.due_raw is not None or t.scheduled_raw is not None for t in triaged),
    }


def summary(root: Path, settings, today: dt.date) -> dict:
    store = TaskStore(root, settings, today)
    numbers = counts(store.open(), today)
    return {**numbers, "unreadable": store.unreadable}

"""The week that ended last Sunday as a card."""

import datetime as dt
from pathlib import Path

from .. import streak, tasks, workspace
from ..chat import Card
from ..streak import record
from ..tasks.model import LIFT_DAYS, Task
from .day import days_of, section, unread, week_block

LONG = 14  # days after its date which a task is put up for a decision
MOST = 8


def _weight(task: Task) -> str:
    """Its priority on the day it was finished, with what the date lifted."""
    if task.priority in ("critical", "prioritized"):
        return task.priority
    if task.when and task.completed:
        days = (dt.date.fromisoformat(task.when) - dt.date.fromisoformat(task.completed)).days
        return "prioritized" if days <= LIFT_DAYS else "other"
    return "other"


def _more(now: int, before: int) -> str:
    if now == before:
        return "as many as the week before"
    return f"{abs(now - before)} {'more' if now > before else 'fewer'} than the week before"


def build(root: Path, today: dt.date | None = None) -> Card:
    settings = workspace.load(root)
    store = tasks.TaskStore(root, settings, today)
    today, every = store.today, store.open()
    skipped = unread(store)
    count = tasks.summary(root, settings, today)
    live = [t for t in every if t.priority != "untriaged"]
    monday = today - dt.timedelta(days=today.weekday() + 7)
    first, last = monday.isoformat(), (monday + dt.timedelta(days=6)).isoformat()
    before = (monday - dt.timedelta(days=7)).isoformat()

    done = [t for t in store.finished((today - monday).days + 60) if t.status == "done"]
    closed = [t for t in done if first <= t.completed <= last]
    earlier = sum(before <= t.completed < first for t in done)
    weights = [_weight(t) for t in closed]
    split = [f"{weights.count(w)} {w}" for w in ("critical", "prioritized", "other") if w in weights]
    due = [t for t in done if t.due and first <= t.due <= last]
    kept = sum(t.completed <= t.due for t in due)
    promised = len(due) + sum(bool(t.due) and first <= t.due <= last for t in live)

    was = ""
    if streak.load(root).on:
        start = record.read(root)["days"].get(first)
        was = f", {start['open']} at the start of the week" if start else ""
    numbers = [
        (
            "Closed",
            f"{len(closed)}, {_more(len(closed), earlier)}" + (f"\n{', '.join(split)}" if split else ""),
        ),
        ("Due dates kept", f"{kept} of {promised}" if promised else "none were due"),
        ("Open now", f"{count['open']}{was}"),
        ("Overdue now", str(count["overdue"])),
    ]
    days = streak.overview(root, today, monday + dt.timedelta(days=6))
    if days["on"] and not days["problem"]:
        numbers.append(("Streak", days_of(days["streak"])))
    limit = (today - dt.timedelta(days=LONG)).isoformat()
    long = sorted((t for t in live if t.when and t.when <= limit), key=lambda t: (t.when, t.title.casefold()))
    part = section(f"Decide: drop or plan again, {LONG} days past their date or more", long, today, MOST)
    return Card(
        title=f"{settings.name}, week {monday.isocalendar()[1]}",
        numbers=numbers,
        block=week_block(days.get("week", [])),
        sections=[part] if part.rows else [],
        empty=f"Nothing is {LONG} days past its date.",
        footer=skipped,
    )

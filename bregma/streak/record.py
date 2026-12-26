"""`.bregma/days.json`: how many tasks were open on each day, seen by looking at the files.

A look compares the tasks with the last look, whoever changed them. Only one place writes: the app
or a job (see `settings`), so two computers never write different days.
"""

import datetime as dt
from pathlib import Path

from .. import store, tasks, workspace
from ..tasks.model import LIFT_DAYS

NAME = "days.json"
KEEP = 400  # days
DUE = ("overdue", "soon", "later", "none")  # together every open task


def buckets(open_tasks: list, today: dt.date) -> dict[str, int]:
    """When the open tasks are due. `soon` is today and the days that lift a task."""
    out = dict.fromkeys(DUE, 0)
    for task in open_tasks:
        days = (dt.date.fromisoformat(task.due) - today).days if task.due else None
        if days is None:
            out["none"] += 1
        else:
            out["overdue" if days < 0 else "soon" if days <= LIFT_DAYS else "later"] += 1
    return out


def _number(value) -> bool:
    return type(value) is int and value >= 0


def _day(text) -> bool:
    try:
        return isinstance(text, str) and dt.date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def read(root: Path) -> dict:
    """{"days": {day: {"open", "end", "neutral", "due", ...}}, "last": {...} or None}. Raises Damaged."""
    data, raw = store.load_file(root, NAME)
    if raw is None:
        return {"schema": 1, "days": {}, "last": None}
    try:
        fine = all(
            _day(day)
            and all(_number(one[key]) for key in ("open", "end", "neutral"))
            and ("due" not in one or (set(one["due"]) == set(DUE) and all(map(_number, one["due"].values()))))
            for day, one in data["days"].items()
        )
        last = data["last"]
        fine = fine and (
            last is None or (_day(last["day"]) and isinstance(last["open"] + last["untriaged"], list))
        )
    except (KeyError, TypeError, AttributeError):
        fine = False
    if not fine:
        raise store.Damaged(f"{store.FOLDER}/{NAME} is damaged. It was left as it is.")
    return data


def look(root: Path, today: dt.date | None = None, neutral: bool = False) -> dict:
    """Bring the days up to date and return them. `neutral`: the open tasks that are new since the
    last look do not count as growth, for tasks brought in from somewhere else."""
    today = today or dt.date.today()
    found = tasks.TaskStore(root, workspace.load(root), today)
    with store.lock(root):
        data = read(root)
        all_open = found.open()
        if found.unreadable:
            return data  # half a picture would look like tasks that went away
        now = {t.name for t in all_open if t.priority != "untriaged"}
        waiting = {t.name for t in all_open if t.priority == "untriaged"}
        last, days = data["last"], data["days"]
        if last and last["day"] > today.isoformat():
            return data  # the clock was wrong once, or is now
        aside = 0
        if last:
            was_open, was_waiting = set(last["open"]), set(last["untriaged"])
            aside = len(now & was_waiting) + (len(now - was_open - was_waiting) if neutral else 0)
        day = today.isoformat()
        if day not in days:
            # what happened since the last look of yesterday belongs to yesterday
            before = days.get((today - dt.timedelta(days=1)).isoformat())
            if before:
                before["end"] = len(now)
                before["neutral"] += aside
            due = buckets([t for t in all_open if t.priority != "untriaged"], today)
            days[day] = {"open": len(now), "end": len(now), "neutral": 0, "due": due}
        else:
            days[day]["end"] = len(now)
            days[day]["neutral"] += aside
        for old in sorted(days)[:-KEEP]:
            del days[old]
        data["last"] = {"day": day, "open": sorted(now), "untriaged": sorted(waiting)}
        if data != read(root):
            store.save_file(root, NAME, data)
    return data

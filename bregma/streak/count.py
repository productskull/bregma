"""The streak, from the days and the files. Reads only.

A day counts when something was closed and the open tasks did not grow. A day on which nothing was
closed and nothing came in is quiet: it neither counts nor breaks. Growth breaks the streak, also
when something was closed. Triaging a task is not growth.
"""

import datetime as dt
from collections import Counter
from pathlib import Path

from .. import store, tasks, workspace
from . import record
from .settings import load

GOOD, GREW, QUIET, AHEAD = "good", "grew", "quiet", "ahead"
BACK = 120


def closed_by_day(found: tasks.TaskStore) -> Counter:
    """How many tasks were done on each day. A dropped one is not an achievement."""
    return Counter(t.completed for t in found.finished(BACK) if t.status == "done")


def judge(days: dict, closed: Counter, day: dt.date) -> str:
    one = days.get(day.isoformat())
    if one is None:
        return QUIET
    if one["end"] - one["neutral"] > one["open"]:
        return GREW
    done = one["closed"] if "closed" in one else closed[day.isoformat()]  # days brought in from a log
    return GOOD if done else QUIET


def _live(days: dict, last: dict | None, found: tasks.TaskStore) -> dict:
    """The days with today as the files are now, without writing it."""
    today = found.today.isoformat()
    now = found.open()
    count = sum(t.priority != "untriaged" for t in now)
    was = set(last["untriaged"]) if last else set()
    aside = sum(t.priority != "untriaged" and t.name in was for t in now)
    out = {day: dict(one) for day, one in days.items()}
    if today in out:
        out[today]["end"] = count
        out[today]["neutral"] += aside
    return out


def overview(root: Path, today: dt.date | None = None, upto: dt.date | None = None) -> dict:
    """What the page, the summary and `bregma streak` show. `upto`: as it stood on that earlier day."""
    if not load(root).on:
        return {"on": False}
    found = tasks.TaskStore(root, workspace.load(root), today)
    today = found.today
    try:
        data = record.read(root)
    except store.Damaged as err:
        return {"on": True, "problem": str(err)}
    days, closed = _live(data["days"], data["last"], found), closed_by_day(found)
    last = upto or today
    run = 0
    for back in range(BACK):
        how = judge(days, closed, last - dt.timedelta(days=back))
        if how == GREW:
            break
        run += how == GOOD
    monday = last - dt.timedelta(days=last.weekday())
    week = [monday + dt.timedelta(days=i) for i in range(7)]
    return {
        "on": True,
        "problem": None,
        "today": today.isoformat(),
        "streak": run,
        "week": [
            {
                "day": d.isoformat(),
                "how": AHEAD if d > today else judge(days, closed, d),
                "closed": closed[d.isoformat()],
            }
            for d in week
        ],
        "closed_this_week": sum(closed[d.isoformat()] for d in week),
    }


def history(root: Path, today: dt.date | None = None, days: int = 100) -> list[dict]:
    """For charts: when the open tasks were due at the start of each day, today as it is now, and how
    many were closed. `due` is None where nobody looked."""
    found = tasks.TaskStore(root, workspace.load(root), today)
    known, closed = record.read(root)["days"], closed_by_day(found)
    now = record.buckets([t for t in found.open() if t.priority != "untriaged"], found.today)
    out = []
    for back in range(days - 1, -1, -1):
        day = (found.today - dt.timedelta(days=back)).isoformat()
        one = known.get(day, {})
        done = one.get("closed", closed[day])
        out.append({"day": day, "due": one.get("due") if back else now, "closed": done})
    return out

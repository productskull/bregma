"""What is open and what was changed, as lines for a terminal."""

import datetime as dt
from pathlib import Path

from ..tasks import TaskError, TaskStore
from ..tasks.show import line as task_line
from ..tasks.show import plain
from . import windows

LISTED = 30
QUIET = dt.timedelta(minutes=2)
HOW = {"page": "on the page", "command": "by a command", "sync": "from the other copy"}


def at(stamp: str, seconds: bool = False) -> str:
    time = dt.datetime.fromisoformat(stamp).astimezone()
    today = time.date() == windows.now().date()
    return time.strftime(("" if today else "%d.%m.%Y ") + ("%H:%M:%S" if seconds else "%H:%M"))


def place(window: dict) -> str:
    """The page in a few words. The heading of a wiki page or a tool can come from outside, so it
    stays out; its address says the same."""
    path = window["address"].partition("?")[0]
    if window["tasks"]:
        return f"Tasks, view {window['tasks']['view']}"
    return "Home" if path == "/" else path.strip("/")


def _tasks(root: Path, settings, shown: dict) -> list[str]:
    rows = [f"Layout {shown['layout']}, {shown['total']} tasks shown"]
    if shown["filters"]:
        filters = (
            f"{key} {' or '.join(v or 'none' for v in values)}" for key, values in shown["filters"].items()
        )
        rows.append(f"Filters: {'; '.join(filters)}")
    store = TaskStore(root, settings)
    if shown["open"]:
        try:
            rows.append(f"Open task: {task_line(store.get(shown['open']))}")
        except TaskError:
            rows.append(f"Open task: {shown['open']}, which is gone")
    else:
        rows.append("No task is open.")
    known = {t.name: t for t in [*store.open(), *store.finished(7)]}
    listed = [task_line(known[n]) if n in known else f"{n} (gone)" for n in shown["shown"][:LISTED]]
    rows += (
        ["Shown, from the top:", *(f"  {i}. {text}" for i, text in enumerate(listed, 1))] if listed else []
    )
    if shown["total"] > len(listed):
        rows.append(f"  and {shown['total'] - len(listed)} more")
    return rows


def now(root: Path, settings, found: list[dict]) -> str:
    if not found:
        return "Bregma is not open in a browser, or nothing was heard of it for hours."
    first, *others = found
    rows = [f"On screen: {place(first)}"]
    if windows.now() - dt.datetime.fromisoformat(first["seen"]) > QUIET:
        rows[0] += f" (last heard of at {at(first['seen'])}, it may be hidden or closed)"
    if not first["tasks"] and first["heading"]:
        rows.append(f"Heading: {first['heading']}")
    if first["tasks"]:
        rows += _tasks(root, settings, first["tasks"])
    if first["editing"]:
        rows.append("The note is being edited and is not saved yet. Do not change it now, ask first.")
    rows += [f"Another window: {place(w)}, last used {at(w['used'])}" for w in others]
    return plain("\n".join(rows))


def change(one: dict) -> str:
    rows = [f"{at(one['at'], seconds=True)}  {HOW[one['by']]}: {one['what']}  {one['name']}".rstrip()]
    rows += [f"  {f['field']}: {f['old'] or 'empty'} -> {f['new'] or 'empty'}" for f in one["fields"]]
    rows += [f"  {line}" for line in one["note"]]
    if one["more"]:
        rows.append(f"  and {one['more']} more lines")
    return plain("\n".join(rows))

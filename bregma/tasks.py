"""Reads task files and counts them.

A task is a `*.md` file directly in the tasks folder that starts with a `---` block. The block is
read line by line, not as YAML, because hand-written titles often hold a colon.
"""

import datetime as dt
import os
import re
import stat
from pathlib import Path

HEAD = 64 * 1024  # bytes of a file that are read
CLOSED = {"done", "dropped", "cancelled", "archived"}
DUE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[T ].*)?")
BUCKETS = ("overdue", "today", "week", "later", "none")


def front_matter(text: str) -> dict[str, str] | None:
    """The `key: value` pairs of the leading block; None without one. A block that is never
    closed gives no pairs, so the file still counts as open work."""
    lines = text.removeprefix("\ufeff").split("\n")
    if lines[0].rstrip() != "---":
        return None
    out: dict[str, str] = {}
    for line in lines[1:]:
        line = line.rstrip()
        if line == "---":
            return out
        if not line or line[0] in " \t#-" or ":" not in line:
            continue  # nested values, lists and comments
        key, value = (part.strip() for part in line.split(":", 1))
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        out.setdefault(key, value)
    return {}


def _read(path: Path, root: Path) -> str | None:
    """The start of a file inside the workspace, or None when it cannot be read."""
    try:
        real = path.resolve(strict=True)
        if not real.is_relative_to(root):
            return None
        fd = os.open(real, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return None
            return f.read(HEAD).decode("utf-8", "replace")
    except (OSError, RuntimeError):
        return None


def _bucket(due: dt.date | None, today: dt.date) -> str:
    if due is None:
        return "none"
    days = (due - today).days
    if days < 0:
        return "overdue"
    if days == 0:
        return "today"
    return "week" if days < 7 else "later"


def summary(root: Path, folder: Path | None, fields: dict[str, str], today: dt.date) -> dict:
    """The numbers of the Tasks overview. `folder` is the resolved tasks folder, or None."""
    due_counts = dict.fromkeys(BUCKETS, 0)
    waiting = bad_dates = unreadable = 0
    files = []
    if folder is not None:
        try:
            with os.scandir(folder) as entries:
                files = [
                    Path(e.path)
                    for e in entries
                    if e.name.endswith(".md") and not e.name.startswith(".") and not e.is_dir()
                ]
        except OSError:
            unreadable = 1
    for path in files:
        text = _read(path, root)
        if text is None:
            unreadable += 1
            continue
        fm = front_matter(text)
        if fm is None:
            continue
        status = fm.get(fields["status"], "").lower()
        if status in CLOSED:
            continue
        waiting += status == "waiting"
        due = None
        value = fm.get(fields["due"], "")
        if value and value.lower() not in ("null", "~"):
            match = DUE.fullmatch(value)
            try:
                due = dt.date.fromisoformat(match[1]) if match else None
            except ValueError:
                due = None
            bad_dates += due is None
        due_counts[_bucket(due, today)] += 1
    return {
        "today": today.isoformat(),
        "open": sum(due_counts.values()),
        "overdue": due_counts["overdue"],
        "due_soon": due_counts["today"] + due_counts["week"],
        "waiting": waiting,
        "due": due_counts,
        "bad_dates": bad_dates,
        "unreadable": unreadable,
    }

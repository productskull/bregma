"""The list of changes: `changes.jsonl` in the state folder, one line for each change.

Writing it never fails a change that was made.
"""

import datetime as dt
import json
import logging
import os
from pathlib import Path

from .. import store
from ..tasks import past
from ..tasks.undo import Change
from .windows import now

NAME = "changes.jsonl"
DAYS, MOST = 7, 500
LINES, LONG = 20, 300
PAGE, COMMAND, SYNC = HOW = ("page", "command", "sync")
log = logging.getLogger("uvicorn.error")


def _short(text: str) -> str:
    return text if len(text) <= LONG else text[:LONG] + " ..."


def _entry(change: Change, names: dict[str, str], back: bool) -> dict:
    """What one change did. `back`: it was taken back, so it went the other way."""
    old, before, new, after = change.old, change.before, change.new, change.after
    if back:
        old, before, new, after = new, after, old, before
    step = past.compare(past.Step("", "", "", ""), before, after, names)
    what = "added" if old is None else "removed" if new is None else "changed"
    return {
        "what": f"taken back: {what}" if back else what,
        "name": (new or old).name,
        "fields": [{**f, "old": _short(f["old"]), "new": _short(f["new"])} for f in step.fields],
        "note": [_short(line) for line in step.note[:LINES]],
        "more": max(0, len(step.note) - LINES),
    }


def tasks(root: Path, how: str, changes: list[Change], names: dict[str, str], back: bool = False) -> None:
    """Note down what was done to task files."""
    real = [c for c in changes if c.new or c.old]
    _safely(root, how, lambda: [_entry(c, names, back) for c in real])


def words(root: Path, how: str, what: str, name: str = "") -> None:
    """Note down something else, in a few words."""
    _safely(root, how, lambda: [{"what": what, "name": name, "fields": [], "note": [], "more": 0}])


def _safely(root: Path, how: str, make) -> None:
    try:
        stamp = now().isoformat(timespec="milliseconds")
        made = [{"at": stamp, "by": how, **entry} for entry in make()]
        if made:
            _write(Path(root), made)
    except Exception:  # the change is made already, whatever happens here
        log.exception("the change was not noted down")


def _write(root: Path, made: list[dict]) -> None:
    folder = store.state_dir(root)
    # a lock of its own, because some changes are noted down while the workspace is locked
    with store.lock(root, "changes.lock"), store.open_dir(folder) as fd:
        kept = _recent(_lines(folder / NAME), now() - dt.timedelta(days=DAYS))
        text = "".join(json.dumps(e, ensure_ascii=True) + "\n" for e in [*kept, *made][-MOST:])
        store.write_atomic(fd, NAME, text.encode("ascii"))


def _lines(path: Path) -> list[dict]:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return []
    out = []
    with os.fdopen(fd, "rb") as f:
        for line in f:
            try:
                entry = store.loads(line)
                dt.datetime.fromisoformat(entry["at"])
                out.append(entry)
            except (ValueError, KeyError, TypeError):
                continue  # a damaged line
    return out


def _recent(entries: list[dict], since: dt.datetime) -> list[dict]:
    return [e for e in entries if dt.datetime.fromisoformat(e["at"]) > since]


def read(root: Path, since: dt.datetime, how: str | None = None) -> list[dict]:
    """The changes after `since`, oldest first."""
    since = max(since, now() - dt.timedelta(days=DAYS))
    found = _recent(_lines(store.state_dir(root) / NAME), since)
    return [e for e in found if how in (None, e["by"])]

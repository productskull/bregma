"""What the open pages last said about themselves: `now.json` in the state folder.

The server is the only one that writes it, commands read it.
"""

import datetime as dt
import re
import threading
from pathlib import Path

from .. import store

NAME = "now.json"
FORGOTTEN = dt.timedelta(hours=12)
MOST, SHOWN = 20, 200
WINDOW = re.compile(r"[a-z0-9-]{4,40}")
KEYS = {"window", "address", "heading", "active", "closed", "editing", "tasks"}
TASK_KEYS = {"view", "layout", "filters", "shown", "total", "open"}


class Unusable(Exception):
    """The page sent something else than docs/NOW.md says."""


def now() -> dt.datetime:
    return dt.datetime.now().astimezone()


def _text(value, limit: int, label: str) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise Unusable(f"{label} must be text of at most {limit} characters.")
    return value.encode("utf-8", "replace").decode()


def _list(value, most: int, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > most:
        raise Unusable(f"{label} must be a list of at most {most}.")
    return [_text(v, 300, label) for v in value]


def _tasks(data) -> dict | None:
    if data is None:
        return None
    if not isinstance(data, dict) or set(data) != TASK_KEYS:
        raise Unusable(f"tasks needs exactly: {', '.join(sorted(TASK_KEYS))}.")
    if not isinstance(data["filters"], dict) or len(data["filters"]) > 20:
        raise Unusable("filters must be a group.")
    if type(data["total"]) is not int or data["total"] < 0:
        raise Unusable("total must be a number.")
    return {
        "view": _text(data["view"], 100, "view"),
        "layout": _text(data["layout"], 20, "layout"),
        "filters": {_text(k, 40, "filters"): _list(v, 100, "filters") for k, v in data["filters"].items()},
        "shown": _list(data["shown"], SHOWN, "shown"),
        "total": data["total"],
        "open": None if data["open"] is None else _text(data["open"], 300, "open"),
    }


def checked(data: dict) -> dict:
    """What a page may say, and nothing else."""
    if set(data) != KEYS:
        raise Unusable(f"This needs exactly: {', '.join(sorted(KEYS))}.")
    if not isinstance(data["window"], str) or not WINDOW.fullmatch(data["window"]):
        raise Unusable("window is not a name for a window.")
    if not all(isinstance(data[k], bool) for k in ("active", "closed", "editing")):
        raise Unusable("active, closed and editing must be true or false.")
    return {
        **{k: data[k] for k in ("window", "active", "closed", "editing")},
        "address": _text(data["address"], 4000, "address"),
        "heading": _text(data["heading"], 300, "heading"),
        "tasks": _tasks(data["tasks"]),
    }


class Windows:
    """The open windows of one server."""

    def __init__(self, root: Path, clock=now):
        self.root, self.clock = Path(root), clock
        self._open: dict[str, dict] = {}
        self._lock = threading.Lock()

    def report(self, data: dict) -> None:
        said = checked(data)
        key, closed = said.pop("window"), said.pop("closed")
        with self._lock:
            time = self.clock()
            stamp = time.isoformat(timespec="seconds")
            old = self._open.pop(key, None)
            if not closed:
                same = old and all(old[k] == v for k, v in said.items() if k != "active")
                used = old["used"] if same and not said["active"] else stamp
                self._open[key] = {**said, "used": used, "seen": stamp}
            self._open = dict(list(self._open.items())[-MOST:])
            folder = store.state_dir(self.root)
            with store.open_dir(folder) as fd:
                store.write_atomic(fd, NAME, store.dumps({"windows": list(self._open.values())}))


def read(root: Path, time: dt.datetime | None = None) -> list[dict]:
    """The windows of the last hours, the one used last first."""
    try:
        found = store.loads((store.state_dir(root) / NAME).read_bytes())["windows"]
        since = (time or now()) - FORGOTTEN
        found = [w for w in found if dt.datetime.fromisoformat(w["seen"]) > since]
        return sorted(found, key=lambda w: dt.datetime.fromisoformat(w["used"]), reverse=True)
    except (OSError, ValueError, KeyError, TypeError):
        return []

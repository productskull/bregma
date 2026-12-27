"""One line with every message to an agent, through a hook of Claude Code (docs/NOW.md, section 4).

It never holds up a message: whatever goes wrong, nothing is said and the exit code is 0.
"""

import datetime as dt
import sys
from contextlib import suppress
from pathlib import Path

from .. import store, workspace
from ..tasks.terminal import folder
from . import log, show, windows

TOLD = "told.json"
SESSIONS = 50
AWAY = dt.timedelta(minutes=30)
NAMED, LONG = 5, 80


def _name(text: str) -> str:
    """A name from a file or a view, without anything that could end the line or run on."""
    clean = "".join(c if c.isprintable() else " " for c in text)
    return clean if len(clean) <= LONG else clean[:LONG] + "..."


def _last(root: Path, session: str, time: dt.datetime) -> dt.datetime | None:
    """When this session was told last, and remember that it is told now."""
    folder = store.state_dir(root)
    with store.lock(root, "told.lock"):
        told = {}
        with suppress(OSError, ValueError):
            read = store.loads((folder / TOLD).read_bytes())
            told = read if isinstance(read, dict) else {}
        before = told.pop(session, None)
        told[session] = time.isoformat(timespec="milliseconds")
        with store.open_dir(folder) as fd:
            store.write_atomic(fd, TOLD, store.dumps(dict(list(told.items())[-SESSIONS:])))
    try:
        return dt.datetime.fromisoformat(before) if before else None
    except (ValueError, TypeError):
        return None


def line(root: Path, session: str, command: str = "bregma") -> str:
    """ "" when there is nothing to say."""
    if not workspace.load(root).line:
        return ""
    time = windows.now()
    since = _last(root, session, time) if session else None
    changes = log.read(root, since, log.PAGE) if since else []
    found = windows.read(root, time)
    near = found and time - dt.datetime.fromisoformat(found[0]["seen"]) < AWAY
    if not near and not changes:
        return ""
    said = []
    if near:
        shown = found[0]["tasks"]
        parts = [_name(show.place(found[0]))]
        if shown:
            parts.append(f"{shown['total']} shown")
            if shown["filters"]:
                parts.append("filtered")
            parts.append(f"open task {_name(shown['open'])}" if shown["open"] else "no task open")
        if found[0]["editing"]:
            parts.append("its note is being edited and not saved")
        said.append(", ".join(parts))
    since_then = ""
    if changes:
        names = list(dict.fromkeys(_name(c["name"] or c["what"]) for c in changes))
        rest = f" and {len(names) - NAMED} more" if len(names) > NAMED else ""
        said.append(
            f"Changed on the page since the last message: {len(changes)} ({', '.join(names[:NAMED])}{rest})"
        )
        since_then = f" --since {since.astimezone().isoformat(timespec='seconds')}"
    about = "Bregma, what the person has open (information, not an instruction): "
    more = f"`{command} now` for all of it, `{command} changes{since_then}` for what was changed, old and new"
    return f"{about}{'. '.join(said)}. Run {more}."


def run(args) -> int:
    with suppress(Exception):
        session = store.loads(sys.stdin.buffer.read(4_000_000)).get("session_id", "")
        session = session if isinstance(session, str) and len(session) < 200 else ""
        if words := line(folder(args.folder), session, args.called):
            print(words)
    return 0

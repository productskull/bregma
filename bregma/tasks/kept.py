"""Changes made by a command, kept on this computer so that a later command can take them back.

One private file for each in the state folder, never in the workspace.
"""

import base64
import datetime as dt
import re
import secrets
from contextlib import suppress
from pathlib import Path

from .. import store as disk
from .. import workspace
from . import files
from .errors import Gone
from .store import TaskStore
from .undo import Change

DAYS, LIMIT = 7, 200
ID = re.compile(r"[0-9a-f]{8}")


def _folder(root: Path) -> Path:
    path = disk.state_dir(root) / "undo"
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def _tidy(folder: Path) -> None:
    oldest = dt.datetime.now().timestamp() - DAYS * 86400
    found = sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for i, path in enumerate(found):
        if i >= LIMIT or path.stat().st_mtime < oldest:
            path.unlink()


def keep(root: Path, changes: list[Change]) -> str | None:
    """The id to take these back with, or None when nothing was changed. Notes them down as well."""
    from ..now import log  # here, because it reads tasks itself

    changes = [c for c in changes if c.new is not None]
    if not changes:
        return None
    root = Path(root).resolve()

    def place(path: Path | None) -> str | None:
        return path.relative_to(root).as_posix() if path else None

    def text(data: bytes | None) -> str | None:
        return base64.b64encode(data).decode() if data is not None else None

    entry = [
        {"old": place(c.old), "before": text(c.before), "new": place(c.new), "after": text(c.after)}
        for c in changes
    ]
    log.tasks(root, log.COMMAND, changes, workspace.load(root).fields)
    folder, key = _folder(root), secrets.token_hex(4)
    with disk.open_dir(folder) as fd:
        disk.write_atomic(fd, f"{key}.json", disk.dumps(entry))
    with suppress(OSError):
        _tidy(folder)
    return key


def _load(root: Path, key: str) -> tuple[Path, list[Change]]:
    if not ID.fullmatch(key):
        raise Gone("There is no change with that id.")
    path = _folder(root) / f"{key}.json"
    root = Path(root).resolve()

    def place(text: str | None) -> Path | None:
        return root / text if text else None

    def data(text: str | None) -> bytes | None:
        return base64.b64decode(text) if text is not None else None

    try:
        entry = disk.loads(path.read_bytes())
        return path, [
            Change(place(c["old"]), data(c["before"]), place(c["new"]), data(c["after"])) for c in entry
        ]
    except FileNotFoundError as err:
        raise Gone("There is no change with that id, or it was taken back or is too old.") from err
    except (ValueError, KeyError, TypeError) as err:
        raise Gone("That change can no longer be read.") from err


def undo(store: TaskStore, key: str) -> list:
    """Take a change back, all of it or nothing. The tasks as they are now; None for a removed one."""
    from ..now import log

    path, changes = _load(store.root, key)
    if any(files.current(c.new) != c.after for c in changes):
        raise Gone("The file has changed since, so it was left as it is.")
    out = [store.undo(change) for change in reversed(changes)]
    log.tasks(store.root, log.COMMAND, changes, store.names, back=True)
    path.unlink()
    return out

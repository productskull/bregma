"""The briefs as files: `.bregma/briefs/<task>.json`. The note of a task is never touched."""

import contextlib
import os
from pathlib import Path

from .. import store

FOLDER = "briefs"
VERDICTS = ("clear", "brief", "ask")


def _folder(root: Path) -> Path | None:
    """The folder, when there is one that is no link."""
    own = Path(root) / store.FOLDER
    folder = own / FOLDER
    if own.is_symlink() or folder.is_symlink() or not folder.is_dir():
        return None
    return folder


def _file(name: str) -> str:
    return f"{name.removesuffix('.md')}.json"


def _fits(data) -> bool:
    if not isinstance(data, dict) or data.get("verdict") not in VERDICTS:
        return False
    texts = ("at", "why", "stands", "start", "decide", "question", "mark", "version")
    lists = ("careful", "sources", "cut", "left_out")
    if not all(isinstance(data.get(k), str) for k in texts):
        return False
    if not all(isinstance(data.get(k), list) and all(isinstance(x, str) for x in data[k]) for k in lists):
        return False
    use, last = data.get("use"), data.get("deadline")
    if not isinstance(use, list) or not all(
        isinstance(u, dict) and isinstance(u.get("what"), str) and isinstance(u.get("text"), str) for u in use
    ):
        return False
    return last is None or (
        isinstance(last, dict) and all(isinstance(last.get(k), str) for k in ("date", "quote"))
    )


def load(root: Path, name: str) -> dict | None:
    """The brief of a task. One that is damaged counts as none and is made again."""
    folder = _folder(root)
    if folder is None:
        return None
    try:
        with store.open_dir(folder) as at:
            fd = os.open(_file(name), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=at)
            with os.fdopen(fd, "rb") as file:
                data = store.loads(file.read(store.MAX_JSON))
    except (OSError, ValueError):
        return None
    return data if _fits(data) else None


def save(root: Path, name: str, brief: dict) -> None:
    """The caller holds the lock."""
    own = Path(root) / store.FOLDER
    if own.is_symlink() or (own / FOLDER).is_symlink():
        raise store.Damaged(f"{store.FOLDER}/{FOLDER} is a symbolic link and is not used.")
    (own / FOLDER).mkdir(parents=True, exist_ok=True)
    with store.open_dir(own / FOLDER) as at:
        store.write_atomic(at, _file(name), store.dumps({"schema": 1, "task": name, **brief}), 0o644)


def tidy(root: Path, names: set[str]) -> None:
    """Briefs of tasks that are finished or gone go. The caller holds the lock."""
    folder = _folder(root)
    wanted = {_file(n) for n in names}
    for path in folder.glob("*.json") if folder else ():
        if path.name not in wanted:
            with contextlib.suppress(OSError):
                path.unlink()

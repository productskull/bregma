"""A folder where another program puts mails. The originals are only read."""

import datetime as dt
import os
import stat
import time
from pathlib import Path

from .hand import TRIES, Hand
from .settings import Folder, Problem

SETTLED = 60  # seconds: a younger file may still be written
MAX_FILE = 30 * 1024 * 1024


def _files(box: Folder) -> list[Path]:
    if not box.path.is_dir():
        raise Problem("missing", f"The folder of {box.id} does not exist.")

    def refuse(err: OSError):
        raise Problem("missing", f"The folder of {box.id} cannot be read: {err.strerror}.")

    out = []
    for place, folders, names in os.walk(box.path, onerror=refuse):
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in names:
            if name.lower().endswith((".eml", ".json")) and not name.startswith("."):
                out.append(Path(place) / name)
    return sorted(out)


def _read(path: Path) -> tuple[bytes, os.stat_result]:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        return f.read(MAX_FILE + 1), os.fstat(f.fileno())


def _look(box: Folder, seen: dict, everything: bool) -> list[tuple[Path, str, os.stat_result]]:
    """The files that wait. `seen` has [size, time of change, failures] for each one."""
    out, there = [], set()
    for path in _files(box):
        try:
            about = path.lstat()
        except OSError:
            continue  # gone a moment ago
        if not stat.S_ISREG(about.st_mode):
            continue
        key = os.fsencode(path.relative_to(box.path)).decode("utf-8", "backslashreplace")
        there.add(key)
        if time.time() - about.st_mtime < SETTLED:
            continue
        old = seen.get(key)
        same = old and old[:2] == [about.st_size, about.st_mtime_ns]
        if everything or not same or 0 < old[2] < TRIES:
            out.append((path, key, about))
    for key in set(seen) - there:
        del seen[key]
    return out


def fetch(box: Folder, root: Path, seen: dict, hand: Hand, start: dt.date, since: dt.date | None) -> None:
    for number, (path, key, about) in enumerate(_look(box, seen, bool(since)), 1):
        old = seen.get(key)
        tries = old[2] if old and old[:2] == [about.st_size, about.st_mtime_ns] else 0
        received = dt.datetime.fromtimestamp(about.st_mtime).astimezone()
        try:
            if about.st_size > MAX_FILE:
                tries, good = TRIES - 1, False  # trying again does not help
            else:
                raw, about = _read(path)
                good = hand.take(raw, received, as_json=path.suffix.lower() == ".json")
        except OSError:
            good = False
        tries = 0 if good else min(tries + 1, TRIES)
        seen[key] = [about.st_size, about.st_mtime_ns, tries]
        if not good:
            hand.unreadable(key, tries)
        if number % 50 == 0:
            hand.save()
    hand.save()


def check(box: Folder, root: Path, seen: dict, start: dt.date) -> list[str]:
    return [f"{len(_look(box, dict(seen), False))} waiting in {box.path}"]

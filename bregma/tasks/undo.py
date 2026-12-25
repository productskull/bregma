"""What a change did to the files, kept in memory for a while so it can be taken back."""

import secrets
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

LIMIT = 200
SECONDS = 10 * 60


@dataclass(frozen=True)
class Change:
    """A file before and after. No `old` means it was added; `old != new` means it was moved."""

    old: Path | None = None
    before: bytes | None = None
    new: Path | None = None
    after: bytes | None = None


class Journal:
    def __init__(self, limit: int = LIMIT, seconds: float = SECONDS, clock: Callable = time.monotonic):
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self._entries: OrderedDict[str, tuple[float, Change]] = OrderedDict()
        self._lock = Lock()

    def add(self, change: Change) -> str:
        key = secrets.token_urlsafe(12)
        with self._lock:
            self._entries[key] = (self.clock(), change)
            while len(self._entries) > self.limit:
                self._entries.popitem(last=False)
        return key

    def take(self, key: str) -> Change | None:
        """The change, once; None when unknown or too old."""
        with self._lock:
            entry = self._entries.pop(key, None)
        if entry is None or self.clock() - entry[0] > self.seconds:
            return None
        return entry[1]

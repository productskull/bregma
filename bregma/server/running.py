"""Whether the code on disk is still the code this process runs.

The UI is read from disk on every load, the server's code only once at start. After an update
the new pages would ask an old server for things it does not know. Compared by content, so
that a change that was taken back does not count.
"""

import hashlib
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent


def code_mark(package: Path = PACKAGE) -> str:
    """One value for all Python files of the app. "" while they cannot be read."""
    mark = hashlib.sha256()
    try:
        for path in sorted(package.rglob("*.py")):
            content = path.read_bytes()
            mark.update(f"{path.relative_to(package)}\0{len(content)}\0".encode())
            mark.update(content)
    except OSError:
        return ""
    return mark.hexdigest()


class Code:
    """Remembers the code at the start of the server."""

    def __init__(self, package: Path = PACKAGE):
        self.package = package
        self.started = code_mark(package)

    def updated(self) -> bool:
        now = code_mark(self.package)
        return bool(self.started and now) and now != self.started

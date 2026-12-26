"""A look before and after a change made here, where the app writes the days itself."""

import datetime as dt
import logging
from contextlib import contextmanager
from pathlib import Path

from .. import store
from .record import look
from .settings import APP, load

log = logging.getLogger("uvicorn.error")


def touch(root: Path, today: dt.date | None = None) -> None:
    """A look, if this is the place that writes the days."""
    settings = load(root)
    if not settings.on or settings.by != APP:
        return
    try:
        look(root, today)
    except (store.Damaged, OSError):  # never a reason for a change to fail
        log.warning("The days for the streak could not be written.")


@contextmanager
def counted(root: Path, today: dt.date | None = None):
    touch(root, today)
    try:
        yield
    finally:
        touch(root, today)

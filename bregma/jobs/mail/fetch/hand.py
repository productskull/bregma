"""What a mailbox gives its mails to: known or not, parsed, written, counted."""

import datetime as dt
from collections.abc import Callable
from pathlib import Path

from .... import store
from .. import Stop
from ..decisions import Decisions
from . import parse

TRIES = 3


class Hand:
    def __init__(
        self, box: str, target: Path, stored: set[str], decided: Decisions, save: Callable[[], None]
    ):
        self.box, self.target, self.stored = box, target, stored
        self.decided, self.save = decided, save
        self.row = {
            "id": box,
            "new": 0,
            "known": 0,
            "partial": 0,
            "failed": 0,
            "needs_person": [],
            "problem": None,
        }

    def _is_known(self, mid: str) -> bool:
        return parse.file_name(mid) in self.stored or mid in self.decided.handled

    def known(self, mid: str) -> bool:
        """Asked before a mail is loaded. Counts it when there is no need to."""
        found = bool(mid) and self._is_known(mid)
        self.row["known"] += found
        return found

    def take(self, raw: bytes, received: dt.datetime, partial: bool = False, as_json: bool = False) -> bool:
        """Store one mail. False when it cannot be read; a fault of this computer's disk is a Stop."""
        try:
            if as_json:
                record = parse.from_json(raw, received, self.box)
            else:
                record = parse.from_mail(raw, received, self.box, partial)
            data = store.dumps(record)
        except Exception:  # one odd mail must never hold up the others
            return False
        if self.known(record["message_id"]):
            return True
        name = parse.file_name(record["message_id"])
        try:
            folder = self.target / record["date"][:10]
            folder.mkdir(exist_ok=True)
            with store.open_dir(folder) as fd:
                store.write_atomic(fd, name, data)
        except OSError as err:
            raise Stop(f"A mail could not be stored: {err.strerror}") from None
        self.stored.add(name)
        self.row["new"] += 1
        self.row["partial"] += partial
        return True

    def unreadable(self, label: str, tries: int) -> None:
        self.row["failed"] += 1
        if tries >= TRIES:
            entry = {"from": "", "subject": parse.short(label), "why": "it cannot be read"}
            self.row["needs_person"].append(entry)

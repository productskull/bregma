"""Fetching mails from mailboxes and folders into `mail.source`. See docs/FETCH.md."""

import datetime as dt
from pathlib import Path

from .. import Stop
from ..decisions import Decisions
from ..settings import Config
from . import folder, imap
from .hand import Hand
from .settings import Folder, Problem, boxes
from .state import State

__all__ = ["check", "complete", "fetch"]


def _chosen(root: Path, config: Config, only: str | None) -> list:
    found = boxes(root, config.fetch, config.source)
    if only is None:
        return found
    if not any(box.id == only for box in found):
        raise Stop(f"mail.fetch has no mailbox {only}.")
    return [box for box in found if box.id == only]


def _kind(box):
    return folder if isinstance(box, Folder) else imap


def _target(source: Path) -> None:
    """Made when it is missing, and then kept out of git: mails do not belong there by accident."""
    try:
        if not source.exists():
            source.mkdir(parents=True)
            (source / ".gitignore").write_text("*\n")
    except OSError as err:
        raise Stop(f"mail.source cannot be made: {err.strerror}") from None
    if not source.is_dir():
        raise Stop("mail.source is not a folder.")


def fetch(root: Path, config: Config, only: str | None = None, since: dt.date | None = None) -> dict:
    """Every mailbox in turn. One that cannot be reached does not hold up the others."""
    chosen = _chosen(root, config, only)
    _target(config.source)
    state = State(root)
    stored = {path.name for path in config.source.glob("*/*.json")}
    decided = Decisions(config.decisions)
    rows = []
    for box in chosen:
        hand = Hand(box.id, config.source, stored, decided, state.save)
        rows.append(hand.row)
        try:
            _kind(box).fetch(box, root, state.of(box.id, box.place), hand, config.start, since)
        except Problem as err:
            hand.row["problem"] = {"code": err.code, "message": err.message}
        except OSError as err:
            words = f"{box.id} did not answer: {err.strerror or err}"
            hand.row["problem"] = {"code": "offline", "message": words}
        finally:
            state.save()  # what is done stays done, also when a run is cut short
    return {"mailboxes": rows}


def complete(report: dict) -> bool:
    return not any(row["problem"] or row["failed"] for row in report["mailboxes"])


def check(root: Path, config: Config, only: str | None = None) -> tuple[list[str], bool]:
    """Lines for the person, and whether every mailbox answered."""
    state, lines, good = State(root), [], True
    for box in _chosen(root, config, only):
        try:
            found = _kind(box).check(box, root, state.of(box.id, box.place), config.start)
        except (Problem, OSError) as err:
            found, good = [str(err)], False
        lines += [f"{box.id}: {line}" for line in found]
    return lines, good

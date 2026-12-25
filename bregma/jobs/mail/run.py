"""All new mails in time order: one run at a time, trying again, and the numbers."""

import datetime as dt
import fcntl
import os
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from ... import store as files
from . import Stop
from .decisions import Decisions
from .match import Board
from .model import Model
from .pipeline import Pipeline, Result
from .source import Mail, read

TRIES = 3
DAILY_FOR = 7


@contextmanager
def only_one(root: Path):
    fd = os.open(files.state_dir(root) / "mail.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("Another mail run is going on.") from None
        yield
    finally:
        os.close(fd)


def empty_report(model: str) -> dict:
    return {
        "created": [],
        "news": [],
        "informational": 0,
        "none": 0,
        "same": 0,
        "left_out": {"account": 0, "newsletter": 0, "calendar": 0, "rule": 0},
        "security": [],
        "failed": 0,
        "needs_person": [],
        "tokens": {"in": 0, "out": 0},
        "model": model,
    }


def may_try(failures: list[dict], now: dt.datetime) -> bool:
    """Every run three times, then once a day for seven days."""
    if len(failures) < TRIES:
        return True
    third = dt.datetime.fromisoformat(failures[TRIES - 1]["at"])
    last = dt.datetime.fromisoformat(failures[-1]["at"])
    return last.date() < now.date() and (now.date() - third.date()).days <= DAILY_FOR


class Run:
    """`out` gets the numbers as they happen, so they survive a run that has to stop."""

    def __init__(self, config, store, model: Model, now: Callable[[], dt.datetime] | None = None):
        self.config, self.model = config, model
        self.now = now or (lambda: dt.datetime.now().astimezone())
        self.decisions = Decisions(config.decisions)
        self.pipeline = Pipeline(config, store, Board(store), self.decisions, model)
        self.out = empty_report(config.model)
        self.records: list[tuple[Mail, Result]] = []

    def go(
        self,
        since: dt.date | None = None,
        until: dt.date | None = None,
        limit: int | None = None,
        progress: Callable[[int, int, Mail, str], None] | None = None,
    ) -> dict:
        try:
            mails, bad = read(self.config.source, since or self.config.start, until)
        except OSError as err:
            raise Stop(f"The mails cannot be read: {err}") from None
        for name in bad:
            self.out["failed"] += 1
            self.out["needs_person"].append({"from": "", "subject": name, "why": "the file cannot be read"})
        done = 0
        for number, mail in enumerate(mails, 1):
            if mail.message_id in self.decisions.handled:
                continue
            if limit is not None and done >= limit:
                break
            outcome = self._one(mail)
            done += outcome is not None
            if progress:
                progress(number, len(mails), mail, outcome or "waiting")
        return self.out

    def _one(self, mail: Mail) -> str | None:
        failures = self.decisions.failures.get(mail.message_id, [])
        result = self.pipeline.recover(mail) or self.pipeline.left_out(mail)
        if result is None:
            if not may_try(failures, self.now()):
                self._needs_person(mail, failures[-1].get("reason", ""))
                return None
            self.model.ready()
            result = self.pipeline.handle(mail)
        self._record(mail, result)
        self._count(mail, result)
        if result.outcome == "failed" and len(self.decisions.failures[mail.message_id]) >= TRIES:
            self._needs_person(mail, result.reason)
        return result.outcome

    def _needs_person(self, mail: Mail, why: str) -> None:
        self.out["needs_person"].append({"from": mail.sender, "subject": mail.subject, "why": why})

    def _record(self, mail: Mail, result: Result) -> None:
        self.records.append((mail, result))
        self.decisions.add(
            mail.day,
            {
                "at": self.now().isoformat(timespec="seconds"),
                "message_id": mail.message_id,
                "from": mail.sender,
                "subject": mail.subject,
                "outcome": result.outcome,
                "reason": result.reason,
                "task": result.task,
                "title": result.title,
                "candidates": result.candidates,
                "due": result.due,
                "due_quote": result.due_quote,
                "summary": result.summary,
                "references": result.references,
                "model": self.config.model if any(result.tokens) else "",
                "tokens": {"in": result.tokens[0], "out": result.tokens[1]},
            },
        )

    def _count(self, mail: Mail, result: Result) -> None:
        out = self.out
        out["tokens"]["in"] += result.tokens[0]
        out["tokens"]["out"] += result.tokens[1]
        entry = {
            "title": result.title,
            "filename": result.task,
            "from": mail.sender,
            "subject": mail.subject,
            "summary": result.summary,
        }
        if result.outcome == "task":
            out["created"].append({**entry, "scheduled": result.due})
        elif result.outcome == "news":
            out["news"].append(entry)
        elif result.outcome == "info":
            out["informational"] += 1
        elif result.outcome in ("none", "same", "failed"):
            out[result.outcome] += 1
        elif result.kind == "security":
            out["security"].append({"from": mail.sender, "subject": mail.subject})
        else:
            out["left_out"][result.kind] += 1

"""One line for each mail in `<decisions>/<mail day>.jsonl`, and what earlier lines tell."""

import datetime as dt
import json
import os
from pathlib import Path

from .text import address, domain, normal_subject


class Decisions:
    def __init__(self, folder: Path):
        self.folder = folder
        self.lines: list[dict] = []
        self.handled: set[str] = set()
        self.failures: dict[str, list[dict]] = {}
        for path in sorted(folder.glob("*.jsonl")) if folder.is_dir() else []:
            for raw in path.read_bytes().split(b"\n"):
                try:
                    line = json.loads(raw)
                    line["message_id"], line["outcome"]
                except (ValueError, KeyError, TypeError):
                    continue  # empty, or half written by a run that was killed
                self._take(line)

    def _take(self, line: dict) -> None:
        self.lines.append(line)
        if line["outcome"] == "failed":
            self.failures.setdefault(line["message_id"], []).append(line)
        else:
            self.handled.add(line["message_id"])

    def add(self, day: dt.date, line: dict) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / f"{day.isoformat()}.jsonl"
        data = json.dumps(line, ensure_ascii=True).encode() + b"\n"
        fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o644)
        try:
            size = os.fstat(fd).st_size
            if size and os.pread(fd, 1, size - 1) != b"\n":
                data = b"\n" + data  # close the half line first
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        self._take(line)

    def tasks_for(self, message_ids: list[str], sender: str, subject: str) -> dict[str, set[str]]:
        """Task names that earlier mails of the same thread, or sender and subject, led to."""
        out: dict[str, set[str]] = {"thread": set(), "sender": set()}
        wanted, plain = set(message_ids), normal_subject(subject)
        for line in self.lines:
            task = line.get("task")
            if not task:
                continue
            same_subject = plain and normal_subject(line.get("subject", "")) == plain
            # without ids to go by, the subject and the sender's domain make the thread
            by_subject = not wanted and same_subject and domain(line.get("from", "")) == domain(sender)
            if line["message_id"] in wanted or by_subject:
                out["thread"].add(task)
            if same_subject and address(line.get("from", "")) == address(sender):
                out["sender"].add(task)
        return out

    def tasks_with_reference(self, references: set[str]) -> set[str]:
        return {
            line["task"]
            for line in self.lines
            if line.get("task") and references & {str(r).casefold() for r in line.get("references", [])}
        }

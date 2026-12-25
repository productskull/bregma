"""Which tasks a mail could be about: open ones and those finished in the last 30 days."""

import re
from dataclasses import dataclass

from ...tasks import Missing
from .decisions import Decisions
from .source import Mail

FINISHED_DAYS = 30
MOST = 5

_WORDS = """
the and for with from about your der die das den dem des ein eine einen und für mit von vom zum zur
bei bis auf pay send book check reply call sign bezahlen senden prüfen antworten
"""
_COMMON = frozenset(_WORDS.split())


@dataclass
class Candidate:
    name: str
    title: str
    finished: bool
    note: str
    sure: bool = True  # false when only the titles are alike


class Board:
    """The tasks as they are now. Notes are read once for each version of a file."""

    def __init__(self, store):
        self.store = store
        self._notes: dict[tuple, str] = {}

    def note(self, task) -> str:
        key = (task.name, getattr(task, "version", None))
        if key not in self._notes:
            try:
                note = self.store.get(task.name).note or ""
            except Missing:  # moved or removed by someone else meanwhile
                note = ""
            self._notes[key] = note
        return self._notes[key]

    def forget(self) -> None:
        self._notes.clear()

    def tasks(self) -> list[tuple[object, bool]]:
        return [(t, False) for t in self.store.open()] + [
            (t, True) for t in self.store.finished(FINISHED_DAYS)
        ]

    def projects(self) -> list[str]:
        return sorted({t.project for t in self.store.open() if t.project})

    def with_marker(self, marker: str) -> Candidate | None:
        for task, finished in self.tasks():
            note = self.note(task)
            if marker in note:
                return Candidate(task.name, task.title, finished, note)
        return None


def words(title: str) -> set[str]:
    return {w for w in re.findall(r"\w{3,}", title.casefold()) if w not in _COMMON}


def alike(one: str, other: str) -> bool:
    a, b = words(one), words(other)
    shared = len(a & b)
    return shared >= 2 and shared / min(len(a), len(b)) > 0.5


def _same_file(name: str, recorded: set[str]) -> bool:
    """The archive may have added -2 to a name."""
    return name in recorded or re.sub(r"-\d{1,3}(\.md)$", r"\1", name) in recorded


def candidates(
    board: Board, decisions: Decisions, mail: Mail, title: str, references: list[str]
) -> list[Candidate]:
    earlier = decisions.tasks_for(mail.reply_to_ids, mail.sender, mail.subject)
    if mail.reply_to_ids and not earlier["thread"]:
        earlier["thread"] = decisions.tasks_for([], mail.sender, mail.subject)["thread"]
    refs = {r.casefold() for r in references}
    by_reference = decisions.tasks_with_reference(refs)
    numbers = [re.compile(rf"(?<![\w-]){re.escape(r)}(?![\w-])") for r in refs]
    ranked = []
    for task, finished in board.tasks():
        score = 0
        if _same_file(task.name, earlier["thread"]):
            score = 4
        elif _same_file(task.name, by_reference):
            score = 3
        elif numbers:
            text = f"{task.title}\n{board.note(task)}".casefold()
            if any(n.search(text) for n in numbers):
                score = 3
        if not score and _same_file(task.name, earlier["sender"]):
            score = 2
        if not score and alike(title, task.title):
            score = 1
        if score:
            ranked.append((score, task, finished))
    ranked.sort(key=lambda r: -r[0])
    return [
        Candidate(t.name, t.title, finished, board.note(t), score > 1) for score, t, finished in ranked[:MOST]
    ]

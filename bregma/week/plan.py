"""Reading the file of a week, and ticking one outcome in it.

The file is `YYYY-Www-week.md` in the notes, with the ISO week it is for. Bregma reads the part under
the heading Outcomes and nothing else, and changes only the mark of one checkbox there.
"""

import datetime as dt
import re
from pathlib import Path

from .. import store, workspace
from ..tasks import TaskError, TaskStore, files
from ..tasks.files import digest
from ..tasks.model import CHECKBOX, FENCE, display
from . import Changed, WeekError

GOALS = "goals.md"
HEADINGS = ("outcomes", "ergebnisse")
HEAD = re.compile(r"#{1,6}\s+(.*?)\s*#*\s*")
OUTCOME = re.compile(r"[-*+][ \t]+\[([ xX])\]\s+(.*\S)\s*")
UNDER = re.compile(r"\s+[-*+]\s+(?:\[[ xX]\]\s+)?(.*\S)\s*")
GOAL = re.compile(r"\s*\((?:goal|ziel):\s*([^()]*)\)\s*$", re.IGNORECASE)
FILE = re.compile(r"[^\s/`\[\](|]+\.md")
WHOLE = re.compile(r"(?:\[\[|`)?([^/`\[\]()|]+\.md)(?:\]\]|`)?")  # the line is one name, also with spaces
MOST = 10  # outcomes that are shown; the skill allows three
MAX_FILE = 256 * 1024


def name_of(day: dt.date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02}"


def _path(root: Path, settings: workspace.Settings, day: dt.date) -> Path | None:
    notes = settings.folders["notes"]
    return notes.real / f"{name_of(day)}-week.md" if notes.real else None


def _read(path: Path | None) -> bytes | None:
    data = files.current(path) if path else None
    return data if data is not None and len(data) <= MAX_FILE else None


def _outcomes(text: str) -> list[dict]:
    """The checkboxes at the top level under the heading, each with the task files named below it."""
    out, inside, fence = [], False, None
    for number, line in enumerate(text.split("\n")):
        line = line.rstrip("\r").removeprefix("\ufeff" if number == 0 else "")
        if match := FENCE.match(line):
            fence = None if fence == match[1] else fence or match[1]
        elif fence:
            continue
        elif match := HEAD.fullmatch(line):
            inside = match[1].casefold() in HEADINGS
        elif not inside:
            continue
        elif match := OUTCOME.fullmatch(line):
            goal = GOAL.search(match[2])
            words = GOAL.sub("", match[2]).strip()
            said = goal[1].strip() if goal else ""
            out.append(
                {
                    "line": number,
                    "raw": line,
                    "text": words,
                    "goal": said,
                    "done": match[1] != " ",
                    "names": [],
                }
            )
        elif out and (match := UNDER.fullmatch(line)):
            whole = WHOLE.fullmatch(match[1])
            out[-1]["names"] += [whole[1]] if whole else FILE.findall(match[1])
    return out[:MOST]


def _tasks(tasks: TaskStore, names: list[str]) -> tuple[list[dict], int]:
    """(the tasks, how many are not there any more). A dropped one no longer counts."""
    found, gone = [], 0
    for name in dict.fromkeys(names):
        try:
            task = tasks.get(name)
        except (TaskError, OSError):
            gone += 1
            continue
        if task.status != "dropped":
            found.append({"name": task.name, "title": task.title, "status": task.status})
    return found, gone


def _used(root: Path, settings: workspace.Settings) -> bool:
    """Whether the person works with weeks or goals at all."""
    notes = settings.folders["notes"].real
    return bool(notes) and (
        (root / GOALS).is_file() or next(notes.glob("????-W??-week.md"), None) is not None
    )


def read(root: Path, today: dt.date | None = None) -> dict:
    root, today = Path(root).resolve(), today or dt.date.today()
    settings = workspace.load(root)
    path = _path(root, settings, today)
    data = _read(path)
    out = {
        "week": name_of(today),
        "used": _used(root, settings),
        "file": None,
        "version": None,
        "outcomes": [],
    }
    if data is None:
        return out
    tasks = TaskStore(root, settings, today)
    for one in _outcomes(display(data.decode("utf-8", "surrogateescape"))):
        found, gone = _tasks(tasks, one.pop("names"))
        out["outcomes"].append(one | {"tasks": found, "gone": gone})
    return out | {"used": True, "file": str(path.relative_to(root)), "version": digest(data)}


def tick(root: Path, version: str, line: int, raw: str, done: bool, today: dt.date | None = None) -> dict:
    """Tick or untick one outcome, if the file is still the one that was shown."""
    root, today = Path(root).resolve(), today or dt.date.today()
    with store.lock(root):
        path = _path(root, workspace.load(root), today)
        data = _read(path)
        if data is None or digest(data) != version:
            raise Changed("The file of the week has changed. Nothing was written.")
        text = data.decode("utf-8", "surrogateescape")
        if not any(o["line"] == line and o["raw"] == raw for o in _outcomes(display(text))):
            raise WeekError("There is no such outcome in this week.")
        lines = text.split("\n")
        body = lines[line].rstrip("\r")
        match = CHECKBOX.fullmatch(body)
        lines[line] = match[1] + ("x" if done else " ") + match[3] + lines[line][len(body) :]
        after = "\n".join(lines).encode("utf-8", "surrogateescape")
        if after != data:
            files.replace(path, after)
    return read(root, today)


def words(one: dict) -> str:
    """How far its tasks are, stated and not judged."""
    tasks = one["tasks"]
    if not tasks:
        return "no tasks yet"
    finished = sum(t["status"] == "done" for t in tasks)
    if finished:
        return f"{finished} of {len(tasks)} {'task' if len(tasks) == 1 else 'tasks'} done"
    return "started" if any(t["status"] == "in-progress" for t in tasks) else "not started"

"""A task, the meaning of its fields, and how a changed value is checked and written."""

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field

from .errors import Invalid
from .frontmatter import Doc, quote

FIELDS = ("title", "status", "priority", "due", "project", "assignee", "waiting_on", "completed")
TYPED = ("status", "priority", "due", "completed")
STATUSES = ("open", "in-progress", "waiting", "done", "dropped")
FINAL = ("done", "dropped")  # setting one of these moves the file to the archive
# words from other tools that also mean closed; the file keeps its own word
CLOSED_WORDS = {"cancelled": "dropped", "archived": "dropped"}
PRIORITIES = ("untriaged", "critical", "prioritized", "backlog")
LIFT_DAYS = 7  # "7 days or less": today and the seven after it, as "Due in 7 days"
DUE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[T ].*)?")
CHECKBOX = re.compile(r"(\s*(?:[-*+]|\d{1,9}[.)])[ \t]+\[)([ xX])(\](?:\s.*)?)", re.DOTALL)
FENCE = re.compile(r"\s{0,3}(```|~~~)")
MAX_TEXT = 500


@dataclass
class Task:
    name: str
    version: str
    editable: bool
    title: str
    status: str = "open"
    status_raw: str | None = None
    priority: str = "backlog"
    priority_raw: str | None = None
    shown_priority: str = "backlog"
    lifted_by: str | None = None
    due: str | None = None
    due_raw: str | None = None
    project: str = ""
    assignee: list[str] = field(default_factory=list)
    waiting_on: str = ""
    completed: str | None = None
    checks: dict = field(default_factory=lambda: {"done": 0, "total": 0})
    place: int | None = None
    note: str | None = None
    other: list[dict] | None = None
    archived: bool = False

    @property
    def closed(self) -> bool:
        return self.status in FINAL

    def json(self, full: bool = False) -> dict:
        out = {k: v for k, v in self.__dict__.items() if k not in ("note", "other", "archived")}
        if full:
            out |= {"note": self.note or "", "other": self.other or []}
        return out


def display(text: str) -> str:
    """Bytes that were not UTF-8 are carried as surrogates; they cannot go into JSON."""
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def people(text: str) -> list[str]:
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return [p.strip().strip("\"'").strip() for p in text.split(",") if p.strip().strip("\"'").strip()]


def parse_date(text: str) -> str | None:
    match = DUE.fullmatch(text)
    try:
        return dt.date.fromisoformat(match[1]).isoformat() if match else None
    except ValueError:
        return None


def field_value(doc: Doc, keys: dict[str, int], names: dict[str, str], name: str) -> str:
    """The text of a field, "" when it is missing, empty, null or nested."""
    i = keys.get(names[name])
    if i is None or doc.nested(i):
        return ""
    value, quoted = doc.value(i, name in TYPED)
    if not quoted and value.lower() in ("null", "~"):
        return ""
    return display(value).replace("\n", " ").replace("\r", " ")


def meaning(values: dict[str, str]) -> dict:
    """What the words of a file mean."""
    status_word, priority_word = values["status"].lower(), values["priority"].lower()
    status, status_raw = status_word or "open", None
    if status not in STATUSES:
        status, status_raw = CLOSED_WORDS.get(status_word, "open"), values["status"]
    priority, priority_raw = priority_word or "backlog", None
    if priority not in PRIORITIES:
        priority, priority_raw = "backlog", values["priority"]
    due = parse_date(values["due"]) if values["due"] else None
    completed = parse_date(values["completed"]) if values["completed"] else None
    return {
        "status": status,
        "status_raw": status_raw,
        "priority": priority,
        "priority_raw": priority_raw,
        "due": due,
        "due_raw": values["due"] if values["due"] and due is None else None,
        "project": values["project"],
        "assignee": people(values["assignee"]),
        "waiting_on": values["waiting_on"],
        "completed": completed,
    }


def lift(task: Task, today: dt.date) -> None:
    task.shown_priority, task.lifted_by = task.priority, None
    if task.priority != "backlog" or task.closed or not task.due:
        return
    if (dt.date.fromisoformat(task.due) - today).days <= LIFT_DAYS:
        task.shown_priority, task.lifted_by = "prioritized", "due"


def checkboxes(note_lines: list[str]) -> dict:
    done = total = 0
    fence = None
    for line in note_lines:
        if match := FENCE.match(line):
            fence = None if fence == match[1] else fence or match[1]
        elif fence is None and (match := CHECKBOX.fullmatch(line.rstrip("\r\n"))):
            total += 1
            done += match[2] != " "
    return {"done": done, "total": total}


# Changing -------------------------------------------------------------------------------------


def _text(name: str, value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise Invalid(f"{name} must be text.")
    if any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value):
        raise Invalid(f"{name} must be a single line without control characters.")
    if len(value) > MAX_TEXT:
        raise Invalid(f"{name} is longer than {MAX_TEXT} characters.")
    return value.strip()


def clean(changes: dict) -> dict:
    """The posted values, checked and in the shape `meaning` gives."""
    if not isinstance(changes, dict):
        raise Invalid("The fields must be an object.")
    out = {}
    for name, value in changes.items():
        if name not in FIELDS:
            raise Invalid(f"{str(name)[:60]} is not a field that can be set.")
        if name == "assignee" and isinstance(value, list):
            out[name] = people(",".join(_text(name, v) for v in value))
            continue
        text = _text(name, value)
        if name == "title":
            if not text:
                raise Invalid("A task needs a title.")
        elif name == "status":
            if text not in STATUSES:
                raise Invalid(f"status must be one of {', '.join(STATUSES)}.")
        elif name == "priority":
            text = text or "backlog"
            if text not in PRIORITIES:
                raise Invalid(f"priority must be one of {', '.join(PRIORITIES)}.")
        elif name in ("due", "completed"):
            if text and (len(text) != 10 or parse_date(text) != text):
                raise Invalid(f"{name} must be a date as YYYY-MM-DD.")
            out[name] = text or None
            continue
        out[name] = people(text) if name == "assignee" else text
    return out


def written(name: str, value) -> str:
    """A cleaned value as it stands in a file."""
    if name == "assignee":
        value = ", ".join(value)
    if name == "priority" and value == "backlog":
        value = ""
    if name in ("due", "completed"):
        return value or ""
    return quote(value)


def apply(doc: Doc, names: dict[str, str], changes: dict) -> None:
    """Change the lines of the fields whose meaning differs from what the file says."""
    for name, value in changes.items():
        keys = doc.keys()
        now = {n: field_value(doc, keys, names, n) for n in FIELDS}
        current = meaning(now) | {"title": now["title"]}
        i = keys.get(names[name])
        if i is not None and doc.nested(i):
            raise Invalid(f"{names[name]} holds a list in the file. Change it in an editor.")
        if current[name] == value and current.get(f"{name}_raw") is None:
            continue
        if i is None and value in (None, "", []):
            continue
        doc.put(names[name], written(name, value), name in TYPED)

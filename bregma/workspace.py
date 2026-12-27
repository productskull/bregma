"""The workspace folder: its name, its known folders and its settings.

Read afresh on every use, so a hand edit shows at once. A value that cannot be used is ignored
and named in `problems`; nothing here raises for what a person typed.
"""

from dataclasses import dataclass
from pathlib import Path

from . import store, theme
from .tasks.model import FIELDS

FOLDER_KEYS = ("inbox", "tasks", "projects", "people", "notes", "reference", "tools", "sources", "wiki")
ARCHIVE = "archive"


@dataclass
class Folder:
    key: str
    path: str  # as configured, relative to the workspace
    exists: bool
    real: Path | None = None  # resolved, only when it exists


@dataclass
class Settings:
    name: str
    folders: dict[str, Folder]
    fields: dict[str, str]
    theme: theme.Theme
    problems: list[str]
    archive: str = ARCHIVE  # as configured, relative to the tasks folder
    sync: bool = False  # keep two copies in step through git
    sync_all: bool = False  # the whole folder, not only tasks and settings
    line: bool = True  # an agent whose hook asks gets a line with every message


def short_text(value, limit: int) -> str | None:
    """A usable piece of text, or None."""
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        return None
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        return None
    return value.strip()


def _group(data: dict, key: str, problems: list, label: str | None = None) -> dict:
    value = data.get(key)
    if value is None or isinstance(value, dict):
        return value or {}
    problems.append(f"{label or key} is not a group of settings and is ignored.")
    return {}


def _folder(root: Path, key: str, mapped: dict, problems: list) -> Folder:
    path = key
    if key in mapped:
        path = short_text(mapped[key], 500)
        if path is None:
            problems.append(f"folders.{key} is not a folder name, {key} is used.")
            path = key
    try:
        real = (root / path).resolve()
        if Path(path).is_absolute() or not real.is_relative_to(root):
            problems.append(f"folders.{key} must stay inside the workspace and is ignored.")
            return Folder(key, path, False)
        exists = real.is_dir()
    except (OSError, ValueError, RuntimeError):
        return Folder(key, path, False)
    return Folder(key, path, exists, real if exists else None)


def _fields(given: dict, problems: list) -> dict[str, str]:
    """The name in the files of each field the app knows. No two fields share one. `scheduled` is
    empty where another field has that name in the files, so such a workspace keeps one date."""
    fields = {}
    for field in FIELDS:
        if field in given:
            other = short_text(given[field], 60)
            if other is None or ":" in other or other[0] in "#-":
                problems.append(f"tasks.fields.{field} is not a field name, {field} is used.")
            else:
                fields[field] = other
    if "scheduled" not in fields and "scheduled" in fields.values():
        fields["scheduled"] = ""  # from before there were two dates: the files have one, under this word
    if "tags" not in fields and "tags" in fields.values():
        fields["tags"] = ""  # from before there were tags: the word is taken
    for field in FIELDS:
        if field not in fields:
            fields[field] = field
    for field in FIELDS:
        if fields[field] != field and list(fields.values()).count(fields[field]) > 1:
            problems.append(f"tasks.fields.{field} is used by another field, {field} is used.")
            fields[field] = field
    return {field: fields[field] for field in FIELDS}


def _archive(root: Path, tasks: Folder, given: dict, problems: list) -> str:
    if "archive" not in given:
        return ARCHIVE
    path = short_text(given["archive"], 500)
    try:
        base = (root / tasks.path).resolve()
        real = (base / path).resolve() if path else None
        usable = path and not Path(path).is_absolute() and real.is_relative_to(root) and real != base
    except (OSError, ValueError, RuntimeError):
        usable = False
    if not usable:
        problems.append(f"tasks.archive is not a folder inside the workspace, {ARCHIVE} is used.")
        return ARCHIVE
    return path


def _sync(data: dict, problems: list) -> tuple[bool, bool]:
    given = _group(data, "sync", problems)
    on, everything = given.get("git", False), given.get("everything", False)
    if not isinstance(on, bool):
        problems.append("sync.git is neither true nor false, so nothing is synced.")
    if not isinstance(everything, bool):
        problems.append("sync.everything is neither true nor false, so only tasks and settings are synced.")
    return on is True, everything is True


def _line(data: dict, problems: list) -> bool:
    line = _group(data, "agent", problems).get("line", True)
    if not isinstance(line, bool):
        problems.append("agent.line is neither true nor false, so agents get no line.")
    return line is True


def load(root: Path) -> Settings:
    root = Path(root).resolve()
    data, damaged = store.read_settings(root)
    problems = [damaged] if damaged else []
    name = root.name or str(root)
    if "name" in data:
        given = short_text(data["name"], 80)
        if given is None:
            problems.append("name is not a short line of text, the folder's name is used.")
        name = given or name
    mapped = _group(data, "folders", problems)
    folders = {key: _folder(root, key, mapped, problems) for key in FOLDER_KEYS}
    tasks = _group(data, "tasks", problems)
    fields = _fields(_group(tasks, "fields", problems, "tasks.fields"), problems)
    archive = _archive(root, folders["tasks"], tasks, problems)
    look = theme.resolve(data.get("theme"))
    sync = _sync(data, problems)
    line = _line(data, problems)
    return Settings(name, folders, fields, look, problems + look.problems, archive, *sync, line)


def save_theme(root: Path, posted: dict) -> dict:
    """Save the look; every other key in the file stays. Returns the saved theme."""
    values = theme.validate(posted)

    def change(data: dict) -> None:
        old = data.get("theme")
        look = dict(old) if isinstance(old, dict) else {}
        look.pop("hue", None)
        look.update(values)
        data.setdefault("schema", 1)
        data["theme"] = look

    return theme.resolve(store.update_settings(root, change)["theme"]).settings()

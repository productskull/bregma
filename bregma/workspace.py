"""The workspace folder: its name, its known folders and its settings.

Read afresh on every use, so a hand edit shows at once. A value that cannot be used is ignored
and named in `problems`; nothing here raises for what a person typed.
"""

from dataclasses import dataclass
from pathlib import Path

from . import store, theme

FOLDER_KEYS = ("inbox", "tasks", "projects", "people", "notes", "reference", "tools")
FIELDS = ("status", "due")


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


def _text(value, limit: int) -> str | None:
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
        path = _text(mapped[key], 500)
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


def load(root: Path) -> Settings:
    root = Path(root).resolve()
    data, damaged = store.read_settings(root)
    problems = [damaged] if damaged else []
    name = root.name or str(root)
    if "name" in data:
        given = _text(data["name"], 80)
        if given is None:
            problems.append("name is not a short line of text, the folder's name is used.")
        name = given or name
    mapped = _group(data, "folders", problems)
    folders = {key: _folder(root, key, mapped, problems) for key in FOLDER_KEYS}
    given = _group(_group(data, "tasks", problems), "fields", problems, "tasks.fields")
    fields = {}
    for field in FIELDS:
        fields[field] = field
        if field in given:
            other = _text(given[field], 60)
            if other is None or ":" in other:
                problems.append(f"tasks.fields.{field} is not a field name, {field} is used.")
            else:
                fields[field] = other
    look = theme.resolve(data.get("theme"))
    return Settings(name, folders, fields, look, problems + look.problems)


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

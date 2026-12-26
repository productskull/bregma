"""The group `brief` in the settings. What cannot be used stops a run before anything is read."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from .. import store, workspace
from . import BriefError

MODEL = "sonnet"
NAME = re.compile(r"[A-Za-z0-9][\w.\[\]-]{0,60}")


@dataclass
class Settings:
    model: str = MODEL
    never: list[str] = field(default_factory=list)  # files and folders that no brief may read
    projects: dict[str, list[str]] = field(default_factory=dict)  # extra files for the tasks of a project
    language: str = "English"
    person: str = ""


def _paths(value, where: str) -> list[str]:
    if not isinstance(value, list) or not all(workspace.short_text(v, 500) for v in value):
        raise BriefError(f"{where} in the settings must be a list of paths.")
    return [v.strip().rstrip("/") for v in value]


def load(root: Path) -> Settings:
    data, damaged = store.read_settings(root)
    if damaged:
        raise BriefError(damaged)
    given = data.get("brief") or {}
    if not isinstance(given, dict):
        raise BriefError("brief in the settings must be a group.")
    model = given.get("model", MODEL)
    if not isinstance(model, str) or not NAME.fullmatch(model):
        raise BriefError("brief.model in the settings is not the name of a model.")
    projects = given.get("projects") or {}
    if not isinstance(projects, dict):
        raise BriefError("brief.projects in the settings must be a group.")
    return Settings(
        model,
        _paths(given.get("never") or [], "brief.never"),
        {k.casefold(): _paths(v, f"brief.projects.{k}") for k, v in projects.items()},
        "German" if data.get("language") == "de" else "English",
        workspace.short_text(data.get("person"), 80) or "",
    )

"""The `streak` part of `.bregma/workspace.json`."""

from dataclasses import dataclass
from pathlib import Path

from .. import store

APP, JOB = "app", "job"


@dataclass
class Settings:
    on: bool = False
    by: str = APP  # who writes the days: the app and its commands, or only a scheduled job


def load(root: Path) -> Settings:
    data, _ = store.read_settings(root)
    given = data.get("streak")
    given = given if isinstance(given, dict) else {}
    return Settings(given.get("on") is True, JOB if given.get("by") == JOB else APP)

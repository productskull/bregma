"""The same job over old mails, writing only into a new folder outside the workspace."""

import dataclasses
import datetime as dt
import sys
from pathlib import Path

from ... import store as files
from ... import workspace
from ...tasks import TaskStore
from . import Stop, report
from .model import Model
from .run import Run
from .settings import load


def _new_folder(root: Path, given: str) -> Path:
    out = Path(given).expanduser()
    if out.exists() or out.is_symlink():
        raise Stop(f"{out} exists already. Give a folder that is new.")
    out = out.resolve()
    if out.is_relative_to(root):
        raise Stop("The folder of a replay must be outside the workspace.")
    return out


def _copy_open_tasks(root: Path, out: Path, prefix: str) -> None:
    settings = workspace.load(root)
    folder = settings.folders["tasks"].real
    if folder is None:
        return
    for task in TaskStore(root, settings).open():
        if not task.name.startswith(f"{prefix}-"):
            (out / "tasks" / task.name).write_bytes((folder / task.name).read_bytes())


def _progress(number: int, total: int, mail, outcome: str) -> None:
    print(f"{number}/{total}  {mail.day:%d.%m.%Y}  {outcome}", file=sys.stderr, flush=True)


def replay(root: Path, out: str, since: dt.date, until: dt.date | None, model: Model | None = None) -> Path:
    """Runs and returns the path of report.md."""
    config = load(root)
    target = _new_folder(root, out)
    model = model or Model(config.model, config.effort)
    model.ready()
    (target / "tasks").mkdir(parents=True)
    (target / "decisions").mkdir()
    (target / files.FOLDER).mkdir()
    data, _ = files.read_settings(root)
    copied = {"folders": {"tasks": "tasks"}, "tasks": data.get("tasks", {})}
    (target / files.FOLDER / files.SETTINGS).write_bytes(files.dumps(copied))
    _copy_open_tasks(root, target, config.prefix)
    config = dataclasses.replace(config, decisions=target / "decisions")
    run = Run(config, TaskStore(target, workspace.load(target)), model)
    path = target / "report.md"
    try:
        run.go(since=since, until=until, progress=_progress)
    finally:  # what was done is worth reading also when the run had to stop
        bad = sum(e["why"] == "the file cannot be read" for e in run.out["needs_person"])
        path.write_text(report.write(run.records, run.out, config.prices, bad), encoding="utf-8")
    return path

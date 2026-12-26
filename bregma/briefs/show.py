"""The briefs for the page and for commands."""

from pathlib import Path

from ..tasks import TaskError, TaskStore
from . import BriefError, keep, run
from .gather import Gatherer
from .settings import load


def state(root: Path, store: TaskStore) -> dict:
    """What a run is doing, and the verdict of every open task that has one."""
    job = run.job(root)
    said, going = job.progress(), job.is_running()
    briefs = {}
    for task in store.open():
        if brief := keep.load(root, task.name):
            last = brief["deadline"]["date"] if brief["deadline"] and not task.due else None
            briefs[task.name] = {"verdict": brief["verdict"], "at": brief["at"], "last_day": last}
    return {
        "running": said.get("running") if going else None,
        "problem": said.get("problem"),
        "failed": said.get("failed") or {},
        "result": said.get("result"),
        "briefs": briefs,
    }


def one(root: Path, store: TaskStore, name: str) -> dict:
    """The brief of a task, and whether what it was made from still says the same."""
    name = store.get(name).name
    brief = keep.load(root, name)
    try:
        fresh = bool(brief) and Gatherer(store, load(root)).material(name).mark == brief["mark"]
    except (BriefError, TaskError, OSError):
        fresh = bool(brief)  # nothing says that it is old; a new run says what is wrong
    return {"name": name, "brief": brief, "fresh": fresh}


def text(brief: dict) -> str:
    """For a terminal and for agents."""
    rows = _parts(brief)
    if last := brief["deadline"]:
        rows += ["", f'The text names a last day: {last["date"]} ("{last["quote"]}")']
    return "\n".join(rows)


def _parts(brief: dict) -> list[str]:
    if brief["verdict"] == "clear":
        return [f"Clear enough without a brief: {brief['why']}"]
    if brief["verdict"] == "ask":
        return [f"Too little is known. {brief['question']}"]
    rows = [f"Where it stands: {brief['stands']}", f"Start here: {brief['start']}"]
    if brief["decide"]:
        rows.append(f"You decide: {brief['decide']}")
    for use in brief["use"]:
        rows += ["", f"{use['what']}:", use["text"]]
    if brief["careful"]:
        rows += ["", "Careful:", *(f"- {c}" for c in brief["careful"])]
    if brief["sources"]:
        rows += ["", f"From: {', '.join(brief['sources'])}"]
    if brief["cut"] or brief["left_out"]:
        rows.append(f"Not read, or not in full: {', '.join([*brief['cut'], *brief['left_out']])}")
    return rows

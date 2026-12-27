"""What happened to a task, from the git history of the workspace. Reads only."""

import difflib
import re
from dataclasses import dataclass, field

from ..sync.git import Git, GitError, SyncProblem
from . import files
from .errors import Invalid
from .model import FIELDS, display
from .store import TaskStore


@dataclass
class Step:
    when: str  # ISO time, "" for what is not committed yet
    who: str
    what: str  # "added", "changed", "moved", "removed"
    name: str  # the path, from the workspace
    fields: list[dict] = field(default_factory=list)  # {"field", "old", "new"}
    note: list[str] = field(default_factory=list)  # changed lines, each with + or - before it


def _stem(path: str) -> str:
    """The name without folder and without the -2 the archive may have added."""
    return files.same(re.sub(r"(-\d{1,3})?\.md$", "", path.rpartition("/")[2]))


def _parts(data: bytes | None, names: dict) -> tuple[dict, list[str]]:
    result = files.analyse(data, names, len(data), False) if data else None
    if not result:
        return {}, display((data or b"").decode("utf-8", "surrogateescape")).splitlines()
    return result[0].values, display(result[1].note()).splitlines()


def compare(step: Step, before: bytes | None, after: bytes | None, names: dict) -> Step:
    """Puts into `step` what differs between two versions of a task file."""
    (old, old_note), (new, new_note) = _parts(before, names), _parts(after, names)
    for key in FIELDS:
        a, b = old.get(key, ""), new.get(key, "")
        if a != b:
            step.fields.append({"field": key, "old": a, "new": b})
    lines = list(difflib.unified_diff(old_note, new_note, n=0, lineterm=""))[2:]
    step.note = [line for line in lines if not line.startswith("@@") and line[1:].strip()]
    return step


def history(store: TaskStore, name: str, limit: int = 20) -> list[Step]:
    """Newest first."""
    path = store._locate(name)[0]
    here = path.relative_to(store.root).as_posix()
    git = Git(store.root)
    try:
        git.text("rev-parse", "HEAD")
    except (GitError, SyncProblem) as err:
        raise Invalid("This workspace has no git history.") from err

    def blob(commit: str, place: str) -> bytes | None:
        try:
            return git.run("show", f"{commit}:./{place}")
        except GitError:
            return None

    out = []
    now, last = files.current(path), blob("HEAD", here)
    if now != last:
        what = "added" if last is None else "changed"
        step = compare(Step("", "", what, here), last, now, store.names)
        # a move that is not committed yet: the older name is still what HEAD knows
        if last is None and (old := _moved_from(store, git, here)):
            step = compare(Step("", "", "moved", here), blob("HEAD", old), now, store.names)
            here = old
        out.append(step)
    log = git.text(
        "-c", "core.quotePath=false", "log", "--follow", "--relative", "-M", "--name-status",
        "--format=@@%H%x09%aI%x09%an", "--", here,
    )  # fmt: skip
    commit, when, who = "", "", ""
    for line in log.splitlines():
        if line.startswith("@@"):
            commit, when, who = line[2:].split("\t", 2)
            continue
        kind, *places = line.split("\t")
        if not places or len(out) >= limit:
            continue
        old, new = places[0], places[-1]
        if kind.startswith("R") and _stem(old) != _stem(new):  # git took another file for this one
            out.append(compare(Step(when, who, "added", new), None, blob(commit, new), store.names))
            break
        what = {"A": "added", "D": "removed", "R": "moved"}.get(kind[:1], "changed")
        before = None if what == "added" else blob(f"{commit}^", old)
        after = None if what == "removed" else blob(commit, new)
        out.append(compare(Step(when, who, what, new), before, after, store.names))
    return out[:limit]


def _moved_from(store: TaskStore, git: Git, here: str) -> str | None:
    for folder in (store.folder, store.archive):
        if folder is None:
            continue
        base = folder.relative_to(store.root).as_posix()
        listed = git.text("-c", "core.quotePath=false", "ls-tree", "--name-only", "HEAD", f"{base}/")
        for place in listed.splitlines():
            if place != here and _stem(place) == _stem(here) and not (store.root / place).exists():
                return place
    return None

"""What the model gets to read for one task: the task, what its note names, and its project.

Code picks the files, never the model. Hidden files, what git ignores, what the settings exclude and
links that lead elsewhere are never read.
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .. import workspace
from ..sync.git import Git, GitError, SyncProblem
from ..tasks import TaskStore
from ..tasks.model import Task
from ..wiki.place import sha
from .settings import Settings

TEXT = (".md", ".markdown", ".txt", ".csv", ".tsv", ".vtt", ".srt")
MOST = 60_000  # characters in all
NOTE = 40_000  # of them for the task itself
ONE = 14_000  # for each other file
FILES = 8
ME = 3_000
_ENDS = "|".join(e[1:] for e in TEXT)
LINKED = re.compile(r"\]\(<?([^)>\n]{1,300}?)>?\)|\[\[([^\]|#\n]{1,300})|`([^`\n]{1,300})`")
BARE = re.compile(rf"[\w./-]{{1,300}}\.(?:{_ENDS})\b")


@dataclass
class Part:
    name: str  # as the person knows it: a path in the workspace
    text: str
    cut: bool = False


@dataclass
class Material:
    task: Task
    parts: list[Part] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    mark: str = ""  # the same as long as the task and the files it names say the same

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.parts)


def _short(text: str, limit: int) -> tuple[str, bool]:
    """The beginning, and a piece of the end, where notes often go on."""
    if len(text) <= limit:
        return text, False
    end = limit // 4
    return f"{text[: limit - end]}\n[... a part in the middle is left out here ...]\n{text[-end:]}", True


class Gatherer:
    def __init__(self, store: TaskStore, settings: Settings):
        self.store, self.settings = store, settings
        self.root = store.root
        self.never = []
        for path in settings.never:
            real = Path(os.path.normpath(self.root / path))
            self.never += [real, real.resolve()]
        self.folders = [f.real for f in (store.settings.folders["tasks"],) if f.real]
        if store.archive:
            self.folders.append(store.archive)
        self._ignored: dict[Path, bool] = {}
        self._git: Git | None = None
        self._in_git = False

    # which files ------------------------------------------------------------------------------

    def _allowed(self, path: Path) -> bool:
        """A plain text file of this workspace that may be read."""
        if path.suffix.lower() not in TEXT or not path.is_relative_to(self.root):
            return False
        if any(part.startswith(".") for part in path.relative_to(self.root).parts):
            return False
        try:
            if path.resolve() != path or not path.is_file():
                return False
        except (OSError, RuntimeError):
            return False
        if any(path.is_relative_to(no) for no in self.never):
            return False
        return not self._is_ignored(path)

    def _is_ignored(self, path: Path) -> bool:
        if self._git is None:
            self._git = Git(self.root)
            try:
                self._in_git = self._git.says("rev-parse", "--is-inside-work-tree")
            except (GitError, SyncProblem):  # no repository, or no git
                self._in_git = False
        if self._in_git and path not in self._ignored:
            name = str(path.relative_to(self.root))
            try:
                # check-ignore refuses the setting that takes names literally, and needs no such thing
                self._git.run("check-ignore", "-q", "--no-index", "--", name, GIT_LITERAL_PATHSPECS="0")
                self._ignored[path] = True
            except GitError as err:
                self._ignored[path] = err.code != 1  # 1 is "not ignored"; anything else is no yes
            except SyncProblem:
                self._ignored[path] = True
        return self._ignored.get(path, False)

    def _find(self, named: str) -> Path | None:
        named = named.strip().removeprefix("./").split("#")[0]
        if not named or "://" in named or "\0" in named:
            return None
        names = [named] if Path(named).suffix else [f"{named}.md"]
        for base in (self.root, *self.folders):
            for name in names:
                path = Path(os.path.normpath(base / name))
                if self._allowed(path):
                    return path
        return None

    def named_in(self, note: str) -> list[Path]:
        """The files a note names, in its order."""
        spots = [(m.start(), next(g for g in m.groups() if g)) for m in LINKED.finditer(note)]
        spots += [(m.start(), m[0]) for m in BARE.finditer(note)]
        found = (self._find(name) for _, name in sorted(spots))
        return list(dict.fromkeys(p for p in found if p))

    def _of_project(self, project: str) -> list[Path]:
        if not project:
            return []
        paths = [self.root / p for p in self.settings.projects.get(project.casefold(), [])]
        folder: workspace.Folder = self.store.settings.folders["projects"]
        if folder.real and "/" not in project:
            paths += [folder.real / project / "README.md"]
        return [p for p in (Path(os.path.normpath(p)) for p in paths) if self._allowed(p)]

    # what they say ----------------------------------------------------------------------------

    def _read(self, path: Path, limit: int) -> Part | None:
        try:
            with path.open("rb") as file:
                text = file.read(4 * 1024 * 1024).decode("utf-8-sig", "replace")
        except OSError:
            return None
        text, cut = _short(text.strip(), limit)
        return Part(str(path.relative_to(self.root)), text, cut) if text else None

    def material(self, name: str) -> Material:
        task = self.store.get(name)
        own = self.store.folder / task.name
        note, cut = _short((task.note or "").strip(), NOTE)
        out = Material(task, [Part(task.name, f"{_fields(task)}\n\n{note or '(The note is empty.)'}", cut)])
        named = [p for p in self.named_in(task.note or "") if p != own]
        project = [p for p in self._of_project(task.project) if p not in named and p != own]
        marked = [_lasting(task), task.note or ""]
        space, count = MOST - len(out.parts[0].text), 0
        for path in [*named, *project]:
            shown = str(path.relative_to(self.root))
            if count == FILES or space < 500:
                out.left_out.append(shown)
                continue
            part = self._read(path, min(ONE, space))
            if part is None:
                continue
            out.parts.append(part)
            space, count = space - len(part.text), count + 1
            if path in named:
                marked += [part.name, part.text]
        me = self.root / "me.md"
        if self._allowed(me) and (part := self._read(me, ME)):
            out.parts.append(part)
        out.mark = sha("\0".join(marked).encode("utf-8", "replace"))
        return out


def _lasting(task: Task) -> str:
    """The fields that change what a brief says. Being moved to another day does not."""
    return "\n".join([task.title, task.due or "", task.project, task.waiting_on])


def _fields(task: Task) -> str:
    rows = [
        ("Title", task.title),
        ("Status", task.status),
        ("Due", task.due or ""),
        ("Planned for", task.scheduled or ""),
        ("Project", task.project),
    ]
    rows += [("For", ", ".join(task.assignee)), ("Waiting on", task.waiting_on)]
    return "\n".join(f"{name}: {value}" for name, value in rows if value)

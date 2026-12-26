"""What the model gets to read for one task: the task, what its note names, and its project.

Code picks the files, never the model. Hidden files, what git ignores, what the settings exclude and
links that lead elsewhere are never read.
"""

import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .. import workspace
from ..sync.git import Git, GitError, SyncProblem
from ..tasks import TaskStore, files
from ..tasks.model import Task
from ..wiki.place import sha
from . import BriefError
from .settings import Settings

TEXT = (".md", ".markdown", ".txt", ".csv", ".tsv", ".vtt", ".srt")
MOST = 60_000  # characters in all
NOTE = 40_000  # of them for the task itself
ONE = 14_000  # for each other file
FILES = 8
NAMED = 200  # names in a note that are looked up
MAX_FILE = 4 * 1024 * 1024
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


def _folded(path: Path) -> tuple[str, ...]:
    """The parts of a path as a disk may take them: upper or lower case, composed or not."""
    return tuple(files.same(part) for part in path.parts)


class KeptOut(BriefError):
    """The settings or git keep this task out of every brief."""


class Gatherer:
    def __init__(self, store: TaskStore, settings: Settings):
        self.store, self.settings = store, settings
        self.root = store.root
        self.never = []
        for path in settings.never:
            real = Path(os.path.normpath(self.root / path))
            self.never += [_folded(real), _folded(real.resolve())]
        self.folders = [f.real for f in (store.settings.folders["tasks"],) if f.real]
        if store.archive:
            self.folders.append(store.archive)
        self._ignored: dict[Path, bool] = {}
        self._git = Git(self.root)
        self._listed: dict[Path, dict[str, str]] = {}

    # which files ------------------------------------------------------------------------------

    def _on_disk(self, path: Path) -> Path | None:
        """The path with the names the disk really has, or None. So one file has one name here."""
        try:
            parts, at = path.relative_to(self.root).parts, self.root
        except ValueError:
            return None
        for part in parts:
            if at not in self._listed:
                try:
                    names = os.listdir(at)
                except OSError:
                    return None
                self._listed[at] = {files.same(n): n for n in names} | {n: n for n in names}
            known = self._listed[at]
            name = known.get(part) or known.get(files.same(part))
            if name is None:
                return None
            at /= name
        return at

    def _allowed(self, path: Path) -> bool:
        """A plain text file of this workspace, by the name the disk has, that the settings let be read."""
        if path.suffix.lower() not in TEXT:
            return False
        if any(part.startswith(".") for part in path.relative_to(self.root).parts):
            return False
        try:
            if path.resolve() != path or not path.is_file():  # a link somewhere on the way
                return False
        except (OSError, RuntimeError):
            return False
        mine = _folded(path)
        return not any(mine[: len(no)] == no for no in self.never)

    def _visible(self, paths: list[Path]) -> list[Path]:
        """Those that git does not ignore. Without a repository nothing is ignored; when there is one and
        git cannot say, nothing is visible."""
        new = [p for p in paths if p not in self._ignored]
        if new:
            hidden = self._ask_git(new)
            self._ignored |= {p: hidden is None or p in hidden for p in new}
        return [p for p in paths if not self._ignored[p]]

    def _ask_git(self, paths: list[Path]) -> set[Path] | None:
        if not any((folder / ".git").exists() for folder in (self.root, *self.root.parents)):
            return set()
        names = {}
        for path in paths:
            name = str(path.relative_to(self.root))
            names |= {name: path, unicodedata.normalize("NFC", name): path}
        data = b"".join(os.fsencode(n) + b"\0" for n in names)
        try:
            # check-ignore does not work with names taken literally, which is the rule elsewhere
            out = self._git.run(
                "check-ignore", "-z", "--stdin", "--no-index", data=data, GIT_LITERAL_PATHSPECS="0"
            )
        except GitError as err:
            return set() if err.code == 1 else None  # 1 is "none of them"
        except SyncProblem:
            return None
        return {names[n] for n in (os.fsdecode(part) for part in out.split(b"\0")) if n in names}

    def _find(self, named: str) -> Path | None:
        named = named.strip().removeprefix("./").split("#")[0]
        if not named or "://" in named or "\0" in named:
            return None
        name = named if Path(named).suffix else f"{named}.md"
        for base in (self.root, *self.folders):
            path = self._on_disk(Path(os.path.normpath(base / name)))
            if path and self._allowed(path):
                return path
        return None

    def named_in(self, note: str) -> list[Path]:
        """The files a note names, in its order."""
        spots = [(m.start(), next(g for g in m.groups() if g)) for m in LINKED.finditer(note)]
        spots += [(m.start(), m[0]) for m in BARE.finditer(note)]
        found = (self._find(name) for _, name in sorted(spots)[:NAMED])
        return self._visible(list(dict.fromkeys(p for p in found if p)))

    def _of_project(self, project: str) -> list[Path]:
        if not project:
            return []
        paths = [self.root / p for p in self.settings.projects.get(project.casefold(), [])]
        folder: workspace.Folder = self.store.settings.folders["projects"]
        if folder.real and "/" not in project:
            paths += [folder.real / project / "README.md"]
        real = (self._on_disk(Path(os.path.normpath(p))) for p in paths)
        return self._visible([p for p in real if p and self._allowed(p)])

    # what they say ----------------------------------------------------------------------------

    def _read(self, path: Path, limit: int) -> Part | None:
        try:
            with path.open("rb") as file:
                text = file.read(MAX_FILE).decode("utf-8-sig", "replace")
        except OSError:
            return None
        text, cut = _short(text.strip(), limit)
        return Part(str(path.relative_to(self.root)), text, cut) if text else None

    def _own(self, name: str) -> Path | None:
        """The file of the task itself, when it may be read. The same rules hold for it."""
        own = self._on_disk(self.store.folder / name) if self.store.folder else None
        return own if own and self._allowed(own) and self._visible([own]) else None

    def keeps_out(self, name: str) -> bool:
        return self._own(name) is None

    def material(self, name: str) -> Material:
        task = self.store.get(name)
        own = self._own(task.name)
        if own is None:
            raise KeptOut("This task is a link, or the settings or git keep it out of briefs.")
        note, cut = _short((task.note or "").strip(), NOTE)
        out = Material(task, [Part(task.name, f"{_fields(task)}\n\n{note or '(The note is empty.)'}", cut)])
        named = [p for p in self.named_in(task.note or "") if p != own]
        project = [p for p in self._of_project(task.project) if p not in named and p != own]
        marked = [_lasting(task), task.note or ""]
        space, count = MOST - len(out.parts[0].text), 0
        for path in named:
            marked += [str(path.relative_to(self.root)), _state(path)]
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
        me = self.root / "me.md"
        if self._allowed(me) and self._visible([me]) and (part := self._read(me, ME)):
            out.parts.append(part)
        out.mark = sha("\0".join(marked).encode("utf-8", "replace"))
        return out


def _state(path: Path) -> str:
    """All of a file, for the mark, also what was cut or did not fit."""
    try:
        with path.open("rb") as file:
            return sha(file.read(MAX_FILE))
    except OSError:
        return ""


def _lasting(task: Task) -> str:
    """The fields that change what a brief says. Another date does not."""
    return "\n".join([task.title, task.project, task.waiting_on])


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

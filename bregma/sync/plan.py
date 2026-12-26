"""Two commits merged beside the working folder: the result is a tree, or what stands in its way.

Task files and the app's own files are merged here by what they mean. Everything else is merged by
git. Nothing in the workspace is touched.
"""

import hashlib
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import store
from ..tasks import files, merge
from ..tasks.merge import BOTH, HERE, THERE, Question, three
from . import shared
from .git import NO_FILE, Git, GitError, SyncProblem

PLAIN = ("100644", "100755")


BRIEFS = f"{store.FOLDER}/briefs/"


@dataclass(frozen=True)
class Blob:
    folder: str  # with a slash at the end, "" for the top
    mode: str
    sha: str


@dataclass
class Places:
    """Where the app's files are, as git names them."""

    tasks: str | None
    archive: str | None
    names: dict[str, str]

    @property
    def folders(self) -> list[str]:
        return [f for f in (self.tasks, self.archive) if f]


@dataclass
class Plan:
    tree: str | None = None
    questions: list[dict] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def question_id(name: str, question: Question) -> str:
    parts = [name, question.field, question.here, question.there]
    text = "".join(f"{len(p)}:{p}" for p in parts)
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:32]


class Planner:
    def __init__(self, git: Git, places: Places, answer: Callable[[str], str | None]):
        self.git, self.places, self.answer = git, places, answer
        self.plan = Plan()
        self.result: dict[str, tuple[str, str] | None] = {}  # path -> (mode, blob), None when gone
        self.renamed: dict[str, str] = {}

    # Reading ----------------------------------------------------------------------------------

    def _blob(self, blob: Blob | None) -> bytes:
        return self.git.run("cat-file", "blob", blob.sha) if blob else b""

    def _write(self, data: bytes) -> str:
        return self.git.text("hash-object", "-w", "--stdin", data=data)

    def _side(self, commit: str) -> dict[str, dict[str, Blob]]:
        """name -> folder -> file, for task files; the app's own files are under their full path."""
        wanted = [*self.places.folders, f"{store.FOLDER}/", BRIEFS]
        out: dict[str, dict[str, Blob]] = {}
        for line in self.git.run("ls-tree", "-z", commit, "--", *wanted).split(b"\0"):
            if not line:
                continue
            info, path = os.fsdecode(line).split("\t", 1)
            mode, kind, sha = info.split()
            head, _, name = path.rpartition("/")
            folder = f"{head}/"
            own = folder in (f"{store.FOLDER}/", BRIEFS)
            known = name.endswith(".json" if folder == BRIEFS else ".md")
            if kind != "blob" or not (name in shared.FILES if own and folder != BRIEFS else known):
                continue
            out.setdefault(path if own else name, {})[folder] = Blob(folder, mode, sha)
        return out

    # Merging ----------------------------------------------------------------------------------

    def run(self, base: str, here: str, there: str) -> Plan:
        sides = [self._side(c) for c in (base, here, there)]
        own = [f"{store.FOLDER}/{name}" for name in shared.FILES]
        own += sorted({n for side in sides for n in side if n.startswith(BRIEFS)})
        taken = {files.same(n) for side in sides for n in side}
        for name in sorted(set().union(*sides) - set(own)):
            spots = [side.get(name, {}) for side in sides]
            if any(len(s) > 1 for s in spots):  # in both folders at once: each is its own file
                for folder in sorted(set().union(*spots)):
                    self._task(name, *(s.get(folder) for s in spots), taken)
            else:
                self._task(name, *(next(iter(s.values()), None) for s in spots), taken)
        for path in own:
            folder = path.rpartition("/")[0] + "/"
            self._own(path, *(side.get(path, {}).get(folder) for side in sides))
        merged, conflicts = self._others(here, there)
        open_paths = {*self.plan.conflicts, *(path for path in conflicts if path not in self.result)}
        self.plan.conflicts = sorted(open_paths)
        if not self.plan.questions and not self.plan.conflicts:
            self.plan.tree = self._tree(merged)
        return self.plan

    def _keep(self, name: str, spots: list[Blob | None], blob: Blob | None) -> None:
        for spot in spots:
            if spot:
                self.result.setdefault(spot.folder + name, None)
        if blob:
            self.result[blob.folder + name] = (blob.mode, blob.sha)

    def _task(self, name: str, base, here, there, taken: set[str]) -> None:
        spots = [base, here, there]
        side = three(base, here, there)
        if side:
            return self._keep(name, spots, here if side == HERE else there)
        if here is None or there is None:  # removed on one side, changed on the other
            return self._keep(name, spots, here or there)
        if here.mode not in PLAIN or there.mode not in PLAIN:
            self.plan.conflicts.append(here.folder + name)
            return
        if base is None and here.sha != there.sha:
            other = files.free_name(name, taken)
            taken.add(files.same(other))
            self.renamed[name] = other
            self._keep(name, spots, there)
            self.result[here.folder + other] = (here.mode, here.sha)
            return
        place = here if three(base and base.folder, here.folder, there.folder) in (HERE, None) else there
        kept = three(base and base.sha, here.sha, there.sha)
        if kept:
            sha = here.sha if kept == HERE else there.sha
        else:
            texts = [self._blob(b) for b in (base, here, there)]
            done = merge.merge(*texts, self.places.names, self._asker(name), self._text)
            if done.data is None:
                title = merge.title_of(texts[1], self.places.names, name)
                self.plan.questions += [self._question(name, title, q) for q in done.open]
                # it is this file's question, so git's own trouble with it is not one more
                return self._keep(name, spots, here)
            sha = self._write(done.data)
            if done.side:
                place = here if done.side == HERE else there
        self._keep(name, spots, Blob(place.folder, here.mode, sha))

    def _asker(self, name: str) -> merge.Ask:
        def ask(question: Question) -> str | None:
            take = self.answer(question_id(name, question))
            return take if take in (HERE, THERE) or (take == BOTH and question.both) else None

        return ask

    def _question(self, name: str, title: str, q: Question) -> dict:
        return {"id": question_id(name, q), "name": name, "title": title, **q.__dict__}

    def _text(self, base: str, here: str, there: str, both: bool) -> str | None:
        """Lines merged by git, without its marks: None when two changes meet, unless `both`."""
        with tempfile.TemporaryDirectory(dir=store.state_dir(self.git.root)) as folder:
            paths = []
            for label, text in (("here", here), ("base", base), ("there", there)):
                path = Path(folder) / label
                path.write_bytes(text.encode("utf-8", "surrogateescape"))
                paths.append(str(path))
            try:
                out = self.git.run("merge-file", "-p", "-q", *(["--union"] if both else []), *paths)
            except GitError as err:
                if 0 < err.code < 128:  # the number of places where changes meet
                    return None
                raise
        return out.decode("utf-8", "surrogateescape")

    def _own(self, path: str, base, here, there) -> None:
        name = path.rpartition("/")[2]
        side = three(base, here, there)
        if side or here is None or there is None:
            blob = (here if side == HERE else there) if side else here or there
            return self._keep(name, [base, here, there], blob)
        texts = [self._blob(b) if b else None for b in (base, here, there)]
        try:
            if here.folder == BRIEFS:
                return self._keep(name, [base, here, there], here if shared.newer(*texts[1:]) else there)
            data = shared.merge(name, *texts, self.renamed)
        except shared.Unusable:
            self.plan.conflicts.append(path)
            return
        self._keep(name, [base, here, there], Blob(here.folder, here.mode, self._write(data)))

    # The rest of the workspace ----------------------------------------------------------------

    def _others(self, here: str, there: str) -> tuple[str, list[str]]:
        """Git's own merge. Without renames, so that no task's text ends up in another file."""
        command = ["-c", "merge.renames=false", "-c", "merge.directoryRenames=false", "merge-tree"]
        command += ["--write-tree", "-z", "--name-only", "--no-messages", here, there]
        try:
            out, clash = self.git.run(*command), False
        except GitError as err:
            if err.code != 1:
                raise
            out, clash = err.out, True
        tree, *paths = [os.fsdecode(p) for p in out.split(b"\0")]
        return tree, sorted({p for p in paths if p}) if clash else []

    def _tree(self, merged: str) -> str:
        """`merged` with the app's own results put in."""
        lines = [
            f"{mode} {sha}\t{path}"
            for path, (mode, sha) in ((p, r or ("0", NO_FILE)) for p, r in self.result.items())
        ]
        lines.sort(key=lambda line: not line.startswith("0 "))  # first make room, then put in
        with tempfile.TemporaryDirectory(dir=store.state_dir(self.git.root)) as folder:
            index = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
            self.git.run("read-tree", merged, **index)
            data = b"".join(os.fsencode(line) + b"\0" for line in lines)
            self.git.run("update-index", "-z", "--index-info", data=data, **index)
            return self.git.text("write-tree", **index)


def make(git: Git, places: Places, here: str, there: str, answer: Callable[[str], str | None]) -> Plan:
    try:
        base = git.text("merge-base", here, there).split()[0]
    except (GitError, IndexError) as err:
        raise SyncProblem("setup", "The two copies have no history in common.") from err
    return Planner(git, places, answer).run(base, here, there)

"""One sync from start to end, and `Syncer`, which decides when one runs."""

import datetime as dt
import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from .. import store, tasks, workspace
from . import plan
from .git import NEEDS, Git, GitError, SyncProblem, failure, unknown

AFTER_CHANGE = 120  # seconds after the last change made in the app
SOON = 60  # coming back to the window this soon after a sync does nothing
AFTER_FAILURE = 600  # the automatic ones wait this long, so nothing keeps asking for a password
TRIES = 3
NOTED = 50  # of the tasks that came in at once, this many are in the list of changes
TOO_LARGE = 50 * 1024 * 1024  # some services refuse larger files, and then every later sync as well
BUSY = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
log = logging.getLogger("uvicorn.error")


def _places(root: Path) -> plan.Places:
    settings = workspace.load(root)
    found = tasks.TaskStore(root, settings)

    def inside(folder: Path | None) -> str | None:
        return f"{folder.relative_to(root).as_posix()}/" if folder and folder != root else None

    home = inside(found.folder or root / settings.folders["tasks"].path)
    return plan.Places(home, inside(found.wanted_archive()), settings.fields)


class Copy:
    """The workspace as a git repository with a copy elsewhere."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.git = Git(self.root)
        self.places = _places(self.root)
        self.everything = workspace.load(self.root).sync_all
        self._check()

    def _check(self) -> None:
        version = self.git.text("version").split()[2].split(".")
        if tuple(int(p) for p in version[:2] if p.isdigit()) < NEEDS:
            raise SyncProblem("setup", f"Syncing needs git {NEEDS[0]}.{NEEDS[1]} or newer.")
        try:
            top = Path(self.git.text("rev-parse", "--show-toplevel")).resolve()
        except GitError as err:
            raise SyncProblem("setup", "This folder is not a git repository.") from err
        if top != self.root:
            raise SyncProblem("setup", "This folder is only a part of a git repository.")
        self._not_busy()
        try:
            branch = self.git.text("symbolic-ref", "-q", "HEAD")
        except GitError as err:
            raise SyncProblem("setup", "No branch is checked out in this folder.") from err
        how = "%(upstream:remotename)%00%(upstream:remoteref)%00%(upstream)"
        self.remote, self.branch, self.tracking = (
            self.git.text("for-each-ref", f"--format={how}", branch) + "\0\0"
        ).split("\0")[:3]
        if not self.branch or self.remote in ("", "."):
            raise SyncProblem("setup", "This branch has no copy elsewhere (no upstream).")

    def _not_busy(self) -> None:
        if any((self.root / self.git.text("rev-parse", "--git-path", name)).exists() for name in BUSY):
            raise SyncProblem("busy", "A merge or rebase is under way in this folder. Finish it first.")

    def _ours(self, path: str) -> bool:
        return self.everything or path.startswith((f"{store.FOLDER}/", *self.places.folders))

    def commit(self) -> None:
        """Commit what changed in the app's folders, or everywhere, by name. What else is staged stays so."""
        self._not_busy()
        folders = ["."] if self.everything else [*self.places.folders, f"{store.FOLDER}/"]
        out = self.git.run("status", "--porcelain=v1", "-z", "-uall", "--no-renames", "--", *folders)
        changed = {}
        for line in out.split(b"\0"):
            path = os.fsdecode(line[3:])
            if path and not (path.rpartition("/")[2].startswith(".") and path.endswith(".tmp")):
                changed[path] = os.fsdecode(line[:2])
        if not changed:
            return
        if self.everything:
            self._not_too_large(changed)

        def listed(paths) -> bytes:
            return b"".join(os.fsencode(p) + b"\0" for p in paths)

        words = "Changes from Bregma" if self.everything else "Tasks from Bregma"
        names = ("--pathspec-from-file=-", "--pathspec-file-nul")
        add = [p for p, how in changed.items() if how != "D "]  # already out of the index
        if add:
            self.git.run("add", "-A", *names, data=listed(add))
        try:
            self.git.run("commit", "-q", "--only", "-m", words, *names, data=listed(changed))
        except GitError as err:
            if self.git.says("diff", "--quiet", "HEAD", "--", *changed):
                return  # it ended up as it was
            raise unknown(err) from err

    def _not_too_large(self, paths) -> None:
        large = []
        for path in paths:
            try:
                if (self.root / path).lstat().st_size > TOO_LARGE:
                    large.append(path)
            except OSError:
                continue  # removed
        if large:
            words = "Files over 50 MB cannot be synced. Move them, or name them in .gitignore."
            raise SyncProblem("blocked", words, large)

    def fetch(self) -> None:
        try:
            self.git.network(
                "fetch",
                "-q",
                "--no-tags",
                "--no-recurse-submodules",
                self.remote,
                f"+{self.branch}:{self.tracking}",
            )
        except GitError as err:
            if "couldn't find remote ref" in err.err:
                raise SyncProblem("setup", "The branch does not exist on the other copy.") from err
            raise failure(err) from err

    def push(self, commit: str) -> bool:
        """False when the other copy has moved on meanwhile."""
        try:
            self.git.network("push", "-q", "--no-recurse-submodules", self.remote, f"{commit}:{self.branch}")
            return True
        except GitError as err:
            if any(w in err.err for w in ("[rejected]", "fetch first", "non-fast-forward")):
                return False
            raise failure(err) from err

    def bring_in(self, answer: Callable[[str], str | None]) -> tuple[str, str, list[dict]]:
        """Merge what was fetched. (this commit, theirs, open questions)."""
        here = self.git.text("rev-parse", "HEAD")
        there = self.git.text("rev-parse", self.tracking)
        if self.git.says("merge-base", "--is-ancestor", there, here):
            return here, there, []
        target = there
        if not self.git.says("merge-base", "--is-ancestor", here, there):
            made = plan.make(self.git, self.places, here, there, answer)
            if made.conflicts:
                raise SyncProblem(
                    "conflict",
                    "These files were changed on both sides and cannot be merged by themselves.",
                    made.conflicts,
                )
            if made.questions:
                return here, there, made.questions
            words = "Merge the other copy (Bregma)"
            target = self.git.text("commit-tree", made.tree, "-p", here, "-p", there, "-m", words)
        # one step, refused as a whole when it would touch a file with uncommitted changes
        self.git.run("merge", "-q", "--ff-only", "--no-overwrite-ignore", target)
        self._note_down(here, target)
        return target, there, []

    def _note_down(self, before: str, after: str) -> None:
        """The tasks that came in, for the list of changes. Never stops a sync."""
        from ..now import log  # here, because it reads tasks itself

        def blob(commit: str, path: str) -> bytes:
            return self.git.run("show", f"{commit}:{path}")

        try:
            if not (folders := self.places.folders):
                return
            out = self.git.run("diff", "--name-status", "-z", "-M", before, after, "--", *folders)
            words = [os.fsdecode(w) for w in out.split(b"\0") if w]
            changes = []
            while words:
                kind, old = words.pop(0), words.pop(0)
                new = words.pop(0) if kind[0] in "RC" else old
                if not new.endswith(".md"):
                    continue
                was = None if kind[0] == "A" else old
                now = None if kind[0] == "D" else new
                changes.append(
                    tasks.Change(
                        was and self.root / was,
                        was and blob(before, was),
                        now and self.root / now,
                        now and blob(after, now),
                    )
                )
                if len(changes) == NOTED:
                    break
            log.tasks(self.root, log.SYNC, changes, self.places.names)
        except (GitError, IndexError):
            log.log.exception("what came in was not noted down")


def _in_the_way(err: GitError) -> list[str]:
    if "overwritten by merge" not in err.err:
        return []
    return [line.strip() for line in err.err.splitlines() if line.startswith("\t")]


def sync(root: Path, answer: Callable[[str], str | None] = lambda key: None) -> list[dict]:
    """Bring both copies to the same state. Returns the open questions; raises SyncProblem."""
    try:
        copy = Copy(root)
        for _ in range(TRIES):
            with store.lock(copy.root):
                copy.commit()
            copy.fetch()
            with store.lock(copy.root):
                copy.commit()
                try:
                    here, there, questions = copy.bring_in(answer)
                except GitError as err:
                    blocked = _in_the_way(err)
                    if not blocked:
                        raise
                    if all(copy._ours(path) for path in blocked):
                        continue  # an editor saved a task just now
                    raise SyncProblem(
                        "blocked",
                        "The other copy changed files that have uncommitted changes here. "
                        "Commit them or put them back, then sync again.",
                        blocked,
                    ) from err
            if questions:
                return questions
            if here == there or copy.push(here):
                return []
    except GitError as err:
        raise unknown(err) from err
    raise SyncProblem("busy", "The files kept changing meanwhile. It is tried again later.")


class Syncer:
    """The state the page shows, and one sync at a time in the background."""

    def __init__(
        self,
        root: Path,
        work: Callable = sync,
        delay: float = AFTER_CHANGE,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.root, self.work, self.delay, self.clock = Path(root), work, delay, clock
        self._lock = threading.Lock()
        self._running = self._again = False
        self._timer: threading.Timer | None = None
        self._last: dt.datetime | None = None
        self._done_at: float | None = None
        self._failed_at: float | None = None
        self._problem: SyncProblem | None = None
        self._questions: list[dict] = []
        self._answers: dict[str, str] = {}

    @property
    def on(self) -> bool:
        return workspace.load(self.root).sync

    def state(self) -> dict:
        on = self.on
        with self._lock:
            problem = self._problem
            return {
                "on": on,
                "running": self._running,
                "last": self._last.isoformat(timespec="seconds") if self._last else None,
                "problem": problem
                and {"code": problem.code, "message": problem.message, "files": problem.files},
                "questions": list(self._questions),
            }

    def _within(self, moment: float | None, seconds: float) -> bool:
        return moment is not None and self.clock() - moment < seconds

    def start(self, asked: bool = False) -> None:
        """Begin a sync behind this call. The automatic ones hold back, see SOON and AFTER_FAILURE."""
        if not self.on:
            return
        with self._lock:
            if self._running:
                self._again = self._again or asked
                return
            if not asked and (
                self._within(self._done_at, SOON) or self._within(self._failed_at, AFTER_FAILURE)
            ):
                return
            self._begin()

    def _begin(self) -> None:
        if self._timer:
            self._timer.cancel()
            self._timer = None
        self._running = True
        threading.Thread(target=self._run, name="sync", daemon=True).start()

    def touch(self) -> None:
        """Something was changed in the app: sync when it has been quiet for a while."""
        if not self.on:
            return
        with self._lock:
            self._wait()

    def _wait(self) -> None:
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(self.delay, self._quiet)
        self._timer.daemon = True
        self._timer.start()

    def _quiet(self) -> None:
        if not self.on:
            return
        with self._lock:
            self._timer = None
            if self._running or self._within(self._failed_at, AFTER_FAILURE):
                self._wait()
            else:
                self._begin()

    def answer(self, answers: dict[str, str]) -> None:
        with self._lock:
            self._answers |= answers
        self.start(asked=True)

    def _run(self) -> None:
        problem, questions = None, []
        try:
            questions = self.work(self.root, self._answers.get)
        except SyncProblem as err:
            problem = err
        except Exception:
            log.exception("sync failed")
            problem = SyncProblem("failed", "Something went wrong while syncing. Nothing more is known here.")
        with self._lock:
            self._running = False
            self._problem = problem
            if problem is None:
                self._questions = questions
            self._failed_at = self.clock() if problem else None
            if problem is None:
                self._done_at = self.clock()
            if problem is None and not questions:
                self._last = dt.datetime.now().astimezone()
                self._answers.clear()
            if self._again:
                self._again = False
                self._begin()

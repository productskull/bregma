"""A run: the tasks of the Today view, or the ones named, a few at a time."""

import datetime as dt
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import background, engine, store, workspace
from ..tasks import TaskError, TaskStore
from ..tasks.filters import Filters, matches
from . import BriefError, keep, settings
from .gather import Gatherer, Material
from .write import Ask, write

AT_ONCE = 3
MOST = 60  # tasks in one run
FAILED = "failed"
UNKNOWN = "It could not be read or written."


def job(root: Path) -> background.Job:
    return background.Job(store.state_dir(root), "brief")


def now() -> dt.datetime:
    return dt.datetime.now().astimezone().replace(microsecond=0)


class Run:
    """`said(name, verdict, words)` hears about each task as it is done."""

    def __init__(self, root: Path, ask: Ask | None = None, today: dt.date | None = None, said=None):
        self.root = Path(root).resolve()
        self.settings = settings.load(self.root)
        self.store = TaskStore(self.root, workspace.load(self.root), today)
        self.ask, self.said = ask or engine.ask, said or (lambda *one: None)
        self.job = job(self.root)
        self._telling = threading.Lock()
        self._stop: engine.Stop | None = None

    # which tasks ------------------------------------------------------------------------------

    def in_today(self) -> list[str]:
        view = Filters(focus="today")
        names = [t.name for t in self.store.open() if matches(t, view, self.store.today)]
        gatherer = Gatherer(self.store, self.settings)
        return [n for n in names if not gatherer.keeps_out(n)]

    def plan(self, names: list[str], again: bool = False) -> list[tuple[Material, bool]]:
        """What would be read for each, and whether the model has to look at it."""
        gatherer = Gatherer(self.store, self.settings)
        found = (self._material(gatherer, name, again) for name in names)
        return [one for one in found if not isinstance(one, Exception)]

    # the work ---------------------------------------------------------------------------------

    def go(self, names: list[str], *, again: bool = False, wanted: bool = False) -> dict[str, str]:
        """The verdict for each task, or `failed`. `wanted`: the person asked for these."""
        try:
            with self.job.only_one():
                self.job.tell(problem=None, failed={}, running=None, result=None)
                try:
                    return self._all(names, again, wanted)
                except Exception as err:
                    known = isinstance(err, (BriefError, engine.Stop, store.Damaged, TaskError))
                    words = str(err) if known else "The run ended unexpectedly. Nothing is lost, try again."
                    self.job.tell(problem={"message": words, "at": now().isoformat()})
                    if not known:
                        raise
                    raise BriefError(words) from err
                finally:
                    self.job.tell(running=None)
        except background.Busy as err:
            raise BriefError(str(err)) from err

    def _all(self, names: list[str], again: bool, wanted: bool) -> dict[str, str]:
        if len(names) > MOST:
            raise BriefError(f"{len(names)} tasks are more than a run takes. At most {MOST}.")
        with store.lock(self.root):
            open_now = {t.name for t in self.store.open()}
            if self.store.folder and not self.store.unreadable:  # a folder that is away finishes nothing
                keep.tidy(self.root, open_now)
        verdicts: dict[str, str] = {}
        failed: dict[str, str] = {}
        began = now().isoformat()
        self.job.tell(running={"done": 0, "total": len(names), "since": began, "names": names})
        gatherer = Gatherer(self.store, self.settings)

        def one(name: str, found: tuple[Material, bool] | Exception) -> None:
            if self._stop:
                return
            verdict, words = self._settled(name, found, wanted)
            if verdict is None:
                return
            with self._telling:
                verdicts[name] = verdict
                if verdict == FAILED:
                    failed[name] = words
                left = [n for n in names if n not in verdicts]
                at = {"done": len(verdicts), "total": len(names), "since": began, "names": left}
                self.job.tell(running=at, failed=failed)
                self.said(name, verdict, words)

        with ThreadPoolExecutor(AT_ONCE) as pool:
            for done in [pool.submit(one, n, self._material(gatherer, n, again)) for n in names]:
                done.result()
        if self._stop:
            raise self._stop
        kinds = (*keep.VERDICTS, FAILED)
        count = {kind: list(verdicts.values()).count(kind) for kind in kinds}
        self.job.tell(result={"at": now().isoformat(), "wanted": wanted, **count})
        return verdicts

    def _material(self, gatherer: Gatherer, name: str, again: bool) -> tuple[Material, bool] | Exception:
        """What would be read, and whether the model has to look at it. One that fails stops no other."""
        try:
            material = gatherer.material(name)
        except (BriefError, TaskError, OSError, ValueError) as err:
            return err
        old = keep.load(self.root, name)
        return material, again or old is None or old["mark"] != material.mark

    def _settled(self, name: str, found, wanted: bool) -> tuple[str | None, str]:
        """(verdict, words), or (None, "") when the whole run has to stop."""
        if isinstance(found, Exception):
            return FAILED, str(found) if isinstance(found, (BriefError, TaskError)) else UNKNOWN
        material, needed = found
        if not needed and (old := keep.load(self.root, name)):
            return old["verdict"], ""
        try:
            return self._one(material, wanted)
        except (ValueError, KeyError, TypeError, store.Damaged):
            return FAILED, UNKNOWN

    def _one(self, material: Material, wanted: bool) -> tuple[str | None, str]:
        name, version = material.task.name, material.task.version
        try:
            brief = write(material, self.settings, self.store.today, wanted, self.ask)
            with store.lock(self.root):
                if self.store.get(name).version != version:
                    return FAILED, "The task was changed meanwhile."
                about = {"at": now().isoformat(), "mark": material.mark, "version": version}
                keep.save(self.root, name, brief | about | {"model": self.settings.model})
            return brief["verdict"], brief["why"]
        except engine.Stop as err:
            self._stop = err
            return None, ""
        except TaskError:
            return FAILED, "The task is gone."
        except (engine.Failed, OSError) as err:
            return FAILED, str(err)

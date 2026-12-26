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
        return [t.name for t in self.store.open() if matches(t, view, self.store.today)]

    def plan(self, names: list[str], again: bool = False) -> list[tuple[Material, bool]]:
        """What would be read for each, and whether the model has to look at it."""
        gatherer, out = Gatherer(self.store, self.settings), []
        for name in names:
            material = gatherer.material(name)
            old = keep.load(self.root, name)
            out.append((material, again or old is None or old["mark"] != material.mark))
        return out

    # the work ---------------------------------------------------------------------------------

    def go(self, names: list[str], *, again: bool = False, wanted: bool = False) -> dict[str, str]:
        """The verdict for each task, or `failed`. `wanted`: the person asked for these."""
        try:
            with self.job.only_one():
                self.job.tell(problem=None, failed={}, running=None, result=None)
                try:
                    return self._all(names, again, wanted)
                except (BriefError, engine.Stop, store.Damaged) as err:
                    self.job.tell(problem={"message": str(err), "at": now().isoformat()})
                    raise BriefError(str(err)) from err
                finally:
                    self.job.tell(running=None)
        except background.Busy as err:
            raise BriefError(str(err)) from err

    def _all(self, names: list[str], again: bool, wanted: bool) -> dict[str, str]:
        if len(names) > MOST:
            raise BriefError(f"{len(names)} tasks are more than a run takes. At most {MOST}.")
        with store.lock(self.root):
            open_now = {t.name for t in self.store.open()}
            if not self.store.unreadable:
                keep.tidy(self.root, open_now)
        verdicts: dict[str, str] = {}
        failed: dict[str, str] = {}
        began = now().isoformat()
        self.job.tell(running={"done": 0, "total": len(names), "since": began, "names": names})
        plan = self.plan(names, again)

        def one(material: Material, needed: bool) -> None:
            name = material.task.name
            words = ""
            if self._stop:
                return
            if needed:
                verdict, words = self._one(material, wanted)
                if verdict is None:
                    return
            else:
                verdict = keep.load(self.root, name)["verdict"]
            with self._telling:
                verdicts[name] = verdict
                if verdict == FAILED:
                    failed[name] = words
                left = [n for n in names if n not in verdicts]
                at = {"done": len(verdicts), "total": len(names), "since": began, "names": left}
                self.job.tell(running=at, failed=failed)
                self.said(name, verdict, words)

        with ThreadPoolExecutor(AT_ONCE) as pool:
            for done in [pool.submit(one, *item) for item in plan]:
                done.result()
        if self._stop:
            raise self._stop
        kinds = (*keep.VERDICTS, FAILED)
        count = {kind: list(verdicts.values()).count(kind) for kind in kinds}
        self.job.tell(result={"at": now().isoformat(), "wanted": wanted, **count})
        return verdicts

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

"""The /api/v1/briefs handlers. A run is a process of its own, as for the wiki."""

import sys
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import background, tasks, workspace
from ..briefs import BriefError, settings, show
from ..briefs.run import job
from .api import ApiError, _body, error


def answer_error(request: Request, exc: BriefError) -> JSONResponse:
    return error(409, "refused", str(exc))


class Starter:
    """Starts `bregma brief` for this workspace: for the Today view, or for one of its own tasks."""

    def __init__(self, root: Path):
        self.root, self._starter = root, background.Starter()

    def command(self, name: str | None) -> list[str]:
        """`name` comes from the folder's listing. It ends in .md, so it is never taken for `today`."""
        head = [sys.executable, "-m", "bregma", "brief", "--folder", str(self.root), "--"]
        return [*head, name or "today"]

    def start(self, name: str | None) -> None:
        settings.load(self.root)
        if not self._starter.start(job(self.root), self.command(name)):
            raise BriefError("Another run is going on. Try again when it is done.")


def _store(request: Request) -> tasks.TaskStore:
    state = request.app.state
    return tasks.TaskStore(state.root, workspace.load(state.root), state.today())


def _state(request: Request) -> JSONResponse:
    return JSONResponse(show.state(request.app.state.root, _store(request)))


def state(request: Request) -> JSONResponse:
    return _state(request)


def one(request: Request) -> JSONResponse:
    return JSONResponse(show.one(request.app.state.root, _store(request), request.path_params["name"]))


async def _start(request: Request, find) -> JSONResponse:
    if await _body(request):
        raise ApiError(422, "invalid", "This needs exactly: nothing.")

    def work():
        request.app.state.briefs.start(find())
        return _state(request)

    return await run_in_threadpool(work)


async def today(request: Request) -> JSONResponse:
    return await _start(request, lambda: None)


async def make(request: Request) -> JSONResponse:
    def find() -> str:
        task = _store(request).get(request.path_params["name"])
        if task.closed:
            raise ApiError(422, "invalid", "This task is finished.")
        return task.name

    return await _start(request, find)

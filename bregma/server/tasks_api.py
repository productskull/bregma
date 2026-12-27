"""The task and view handlers of /api/v1. Request checks and the session are done before."""

import datetime as dt

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import streak, tasks, workspace
from ..now import log
from ..tasks import model, views
from .api import ApiError, _body

FINISHED_DAYS = 7


def _store(request: Request) -> tasks.TaskStore:
    state = request.app.state
    return tasks.TaskStore(state.root, workspace.load(state.root), state.today())


def _folder(store: tasks.TaskStore) -> dict:
    entry = store.settings.folders["tasks"]
    return {"path": entry.path, "exists": entry.exists}


def tasks_summary(request: Request) -> JSONResponse:
    state = request.app.state
    settings = workspace.load(state.root)
    numbers = tasks.summary(state.root, settings, state.today())
    folder = settings.folders["tasks"]
    numbers["streak"] = streak.overview(state.root, state.today())
    return JSONResponse({"folder": {"path": folder.path, "exists": folder.exists}, **numbers})


def task_list(request: Request) -> JSONResponse:
    store = _store(request)
    today: dt.date = store.today
    open_tasks = store.open()
    unreadable = store.unreadable
    finished = [t for t in store.finished(FINISHED_DAYS) if t.status == "done"]
    return JSONResponse(
        {
            "today": today.isoformat(),
            "folder": _folder(store),
            "two_dates": bool(store.names["scheduled"]),
            "tasks": [t.json() for t in open_tasks],
            "finished": [t.json() for t in finished],
            "bad_dates": sum(
                bool(t.due_raw or t.scheduled_raw) and t.priority != "untriaged" for t in open_tasks
            ),
            "unreadable": unreadable,
        }
    )


def task_get(request: Request) -> JSONResponse:
    return JSONResponse(_store(request).get(request.path_params["name"]).json(full=True))


def views_get(request: Request) -> JSONResponse:
    return JSONResponse(views.load(request.app.state.root))


# Writes ---------------------------------------------------------------------------------------


def _only(data: dict, *keys: str) -> None:
    if unknown := set(data) - set(keys):
        raise ApiError(422, "invalid", f"{sorted(unknown)[0][:60]!a} is not expected here.")


def _version(data: dict) -> str:
    version = data.get("version")
    if not isinstance(version, str):
        raise ApiError(422, "invalid", "The version of the file is missing.")
    return version


def _answer(request: Request, store: tasks.TaskStore, task, status: int = 200, full: bool = False):
    undo = request.app.state.undo.add(store.last)
    log.tasks(store.root, log.PAGE, [store.last], store.names)
    return JSONResponse({"task": task.json(full=full), "undo": undo}, status_code=status)


async def task_create(request: Request) -> JSONResponse:
    data = await _body(request)
    _only(data, "note", *model.FIELDS)
    note = data.pop("note", None)

    def work():
        store = _store(request)
        fields = {k: v for k, v in data.items() if v is not None}
        return _answer(request, store, store.create(fields, "" if note is None else note), 201)

    return await run_in_threadpool(work)


async def task_change(request: Request) -> JSONResponse:
    data = await _body(request)
    _only(data, "version", "set", "note")
    changes, note = data.get("set"), data.get("note")
    version = _version(data)
    if changes is None and note is None:
        raise ApiError(422, "invalid", "Send the fields to set, the note, or both.")

    def work():
        store = _store(request)
        try:
            task = store.change(request.path_params["name"], version, changes, note)
        except tasks.Missing as err:
            raise tasks.Changed("The file is gone. Nothing was written.") from err
        return _answer(request, store, task)

    return await run_in_threadpool(work)


async def task_check(request: Request) -> JSONResponse:
    data = await _body(request)
    _only(data, "version", "line", "text", "checked")
    version = _version(data)

    def work():
        store = _store(request)
        try:
            task = store.check(
                request.path_params["name"],
                version,
                data.get("line"),
                data.get("text"),
                data.get("checked"),
            )
        except tasks.Missing as err:
            raise tasks.Changed("The file is gone. Nothing was written.") from err
        return _answer(request, store, task, full=True)

    return await run_in_threadpool(work)


async def undo(request: Request) -> JSONResponse:
    def work():
        change = request.app.state.undo.take(request.path_params["id"])
        if change is None:
            raise tasks.Gone()
        store = _store(request)
        task = store.undo(change)
        log.tasks(store.root, log.PAGE, [change], store.names, back=True)
        return JSONResponse({"task": task.json() if task else None})

    return await run_in_threadpool(work)


async def order_put(request: Request) -> JSONResponse:
    data = await _body(request)
    _only(data, "name", "above", "before")

    def work():
        store = _store(request)
        names = store.place(data.get("name"), data.get("above", []), data.get("before"))
        log.words(store.root, log.PAGE, "moved in the order", data["name"])
        return JSONResponse({"order": names})

    return await run_in_threadpool(work)


async def views_put(request: Request) -> JSONResponse:
    data = await _body(request)
    _only(data, "version", "views")

    def work():
        return JSONResponse(views.save(request.app.state.root, data.get("version"), data.get("views")))

    return await run_in_threadpool(work)

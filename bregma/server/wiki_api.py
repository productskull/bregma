"""The /api/v1/wiki handlers. A run is a process of its own, so it goes on when the server ends."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import store
from ..wiki import Changed, Missing, WikiError, feed, show, sources
from ..wiki.place import Place
from .api import ApiError, _body, error

MAX_TEXT = 400_000


def answer_error(request: Request, exc: WikiError) -> JSONResponse:
    if isinstance(exc, Missing):
        return error(404, "not_found", str(exc))
    return error(409, "changed" if isinstance(exc, Changed) else "refused", str(exc))


class Starter:
    """Starts `bregma wiki run` for this workspace. Nothing from outside is part of the command."""

    def __init__(self, root: Path):
        self.root, self._lock = root, threading.Lock()

    def command(self) -> list[str]:
        return [sys.executable, "-m", "bregma", "wiki", "run", str(self.root)]

    def start(self) -> None:
        place = Place(self.root)
        with self._lock:
            place.ready()
            if place.is_running():
                return
            log = os.open(place.state / "wiki-run.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                done = subprocess.Popen(
                    self.command(), stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True
                )
            finally:
                os.close(log)
            threading.Thread(target=done.wait, daemon=True).start()
            # the answer should already show it
            until = time.monotonic() + 5
            while time.monotonic() < until and done.poll() is None and not place.is_running():
                time.sleep(0.05)


def _place(request: Request) -> Place:
    return Place(request.app.state.root)


def _state(request: Request) -> JSONResponse:
    return JSONResponse(show.state(_place(request)))


def state(request: Request) -> JSONResponse:
    return _state(request)


def _fields(data: dict, kinds: dict[str, type | tuple]) -> dict:
    if set(data) != set(kinds) or not all(type(data[k]) in _several(kind) for k, kind in kinds.items()):
        raise ApiError(422, "invalid", f"This needs exactly: {', '.join(kinds) or 'nothing'}.")
    return data


def _several(kind) -> tuple:
    return kind if isinstance(kind, tuple) else (kind,)


async def run(request: Request) -> JSONResponse:
    _fields(await _body(request), {})

    def work():
        request.app.state.wiki.start()
        return _state(request)

    return await run_in_threadpool(work)


def _text(data: dict) -> str:
    if not data["text"].strip():
        raise ApiError(422, "invalid", "There is no text yet.")
    if len(data["text"]) > MAX_TEXT:
        raise ApiError(422, "invalid", "At most 400,000 characters at once.")
    return data["text"]


async def add(request: Request) -> JSONResponse:
    given = {**dict.fromkeys(("title", "from", "date", "link"), ""), **await _body(request)}
    data = _fields(given, dict.fromkeys(("title", "from", "date", "link", "text"), str))
    text = _text(data)

    def work():
        place = _place(request)
        place.ready()
        sources.add(place, text, **{k: data[k] for k in ("title", "from", "date", "link")})
        return _state(request)

    return await run_in_threadpool(work)


async def correct(request: Request) -> JSONResponse:
    data = _fields(await _body(request), {"text": str, "page": str, "line": str})
    text = _text(data)

    def work():
        place = _place(request)
        place.ready()
        if data["page"] and data["page"] not in feed.page_files(place):
            raise Missing("There is no page at this address.")
        sources.correct(place, text, data["page"], data["line"])
        request.app.state.wiki.start()
        return _state(request)

    return await run_in_threadpool(work)


def entries(request: Request) -> JSONResponse:
    ask = request.query_params
    found, more = feed.chosen(
        _place(request),
        ask.get("before", ""),
        ask.get("needs") == "1",
        ask.get("page", ""),
        ask.get("source", ""),
    )
    return JSONResponse({"entries": found, "more": more})


def _on_entry(kinds: dict, change):
    async def handler(request: Request) -> JSONResponse:
        data = _fields(await _body(request), kinds)

        def work():
            place = _place(request)
            place.ready()
            with store.lock(place.root):
                return JSONResponse(change(place, request.path_params["id"], *data.values()))

        return await run_in_threadpool(work)

    return handler


undo = _on_entry({"change": (int, type(None))}, feed.undo)
settle = _on_entry({"conflict": int}, feed.settle)


async def take_place(request: Request) -> JSONResponse:
    data = _fields(await _body(request), {"place": int, "take": bool})

    def work():
        place = _place(request)
        place.ready()
        with store.lock(place.root):
            entry_id = request.path_params["id"]
            return JSONResponse(feed.take_place(place, entry_id, data["place"], data["take"]))

    return await run_in_threadpool(work)


async def again(request: Request) -> JSONResponse:
    _fields(await _body(request), {})

    def work():
        place = _place(request)
        place.ready()
        with store.lock(place.root):
            feed.forget_failure(place, request.path_params["id"])
        request.app.state.wiki.start()
        return _state(request)

    return await run_in_threadpool(work)


def pages(request: Request) -> JSONResponse:
    return JSONResponse({"pages": show.pages(_place(request), request.query_params.get("q", ""))})


def page(request: Request) -> JSONResponse:
    return JSONResponse(show.page(_place(request), request.query_params.get("path", "")))


def source(request: Request) -> JSONResponse:
    return JSONResponse(show.source(_place(request), request.query_params.get("id", "")))

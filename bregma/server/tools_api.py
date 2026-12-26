"""The /api/v1/tools handlers. A run is a process of its own: `bregma tool run`, with a tool that is there."""

import json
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
from ..tools import NotAllowed, NoTool, ToolError, describe
from ..tools import run as runs
from .api import ApiError, _body, error


def answer_error(request: Request, exc: ToolError) -> JSONResponse:
    if isinstance(exc, NoTool):
        return error(404, "not_found", str(exc))
    return error(409, "changed" if isinstance(exc, NotAllowed) else "refused", str(exc))


def _state(root: Path) -> JSONResponse:
    settings = describe.home(root)
    rows = [runs.about(root, tool) for tool in describe.every(root)]
    return JSONResponse({"exists": settings is not None, "tools": rows})


def state(request: Request) -> JSONResponse:
    return _state(request.app.state.root)


def _start(root: Path, tool_id: str, given: dict) -> None:
    tool = describe.get(root, tool_id)
    describe.values(tool, given)  # said now, not in the log
    if runs.state(root, tool) != "ready":
        raise NotAllowed(f"{tool.name} is new or was changed. Look at it and allow it first.")
    if runs.running(root, tool.id):
        return
    before = runs.last(root, tool)
    # the id is the name of a folder that is there; what was typed goes in as data
    command = [sys.executable, "-m", "bregma", "tool", "run", tool.id, "--folder", str(root), "--stdin"]
    log = os.open(store.state_dir(root) / "tool-run.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        done = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=log, stderr=log, start_new_session=True
        )
    finally:
        os.close(log)
    done.stdin.write(json.dumps(given).encode())
    done.stdin.close()
    threading.Thread(target=done.wait, daemon=True).start()
    # a quick one is done with this answer, a slow one already shows as running
    until = time.monotonic() + 2
    while time.monotonic() < until and done.poll() is None and runs.last(root, tool) == before:
        time.sleep(0.05)


def _with_tool(kinds: dict, work):
    async def handler(request: Request) -> JSONResponse:
        data = await _body(request)
        if set(data) != set(kinds) or not all(type(data[k]) is kind for k, kind in kinds.items()):
            raise ApiError(422, "invalid", f"This needs exactly: {', '.join(kinds)}.")

        def go():
            root = request.app.state.root
            work(root, request.path_params["id"], *(data[k] for k in kinds))
            return _state(root)

        return await run_in_threadpool(go)

    return handler


run = _with_tool({"inputs": dict}, _start)
allow = _with_tool(
    {"mark": str}, lambda root, tool_id, seen: runs.allow(root, describe.get(root, tool_id), seen)
)

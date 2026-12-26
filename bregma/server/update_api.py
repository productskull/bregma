"""The /api/v1/setup and /api/v1/update handlers: whether the workspace is behind, and asking PyPI.

Nothing here installs or writes anything. PyPI is asked only by the POST, which a click makes.
"""

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import __version__, versions
from ..setup import plan as plans
from ..update import installed, pypi
from .api import ApiError, _body


def setup_state(request: Request) -> JSONResponse:
    root = request.app.state.root
    return JSONResponse({"behind": plans.behind(root), "command": plans.command(root)})


async def check(request: Request) -> JSONResponse:
    if await _body(request):
        raise ApiError(422, "invalid", "The check takes nothing.")
    try:
        newest = await run_in_threadpool(pypi.newest)
    except pypi.NoAnswer as err:
        raise ApiError(502, "no_answer", str(err)) from err
    return JSONResponse(
        {
            "newest": newest,
            "newer": versions.newer(newest, __version__),
            "notes": pypi.NOTES,
            "installed": installed.look().kind,
        }
    )

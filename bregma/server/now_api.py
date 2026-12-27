"""The page says what it shows (docs/NOW.md), and the words for changes that are no tasks."""

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..now import log, windows
from .api import ApiError, _body

PATH = "/api/v1/now"
OTHER = {
    "/api/v1/views": "saved the views",
    "/api/v1/theme": "changed the look",
    "/api/v1/week/check": "marked an outcome of the week",
    "/api/v1/wiki/add": "added something to the wiki",
    "/api/v1/wiki/correct": "corrected the wiki",
    "/api/v1/wiki/feed/": "settled an entry in the feed of the wiki",
}


async def put(request: Request) -> JSONResponse:
    data = await _body(request)
    try:
        await run_in_threadpool(request.app.state.windows.report, data)
    except windows.Unusable as err:
        raise ApiError(422, "invalid", str(err)) from err
    return JSONResponse({"ok": True})


def note(request: Request) -> None:
    """After a change on the page. Tasks are noted down with more, where they are changed."""
    path = request.url.path
    for start, what in OTHER.items():
        if path == start or (start.endswith("/") and path.startswith(start)):
            log.words(request.app.state.root, log.PAGE, what)

"""The /api/v1/status handler. Reading only: checks run in a terminal, never in the server."""

import datetime as dt

from starlette.requests import Request
from starlette.responses import JSONResponse

from ..status.report import overview


def state(request: Request) -> JSONResponse:
    return JSONResponse(overview(request.app.state.root, dt.datetime.now().astimezone()))

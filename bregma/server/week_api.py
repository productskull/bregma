"""The /api/v1/week handlers."""

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..week import Changed, WeekError, plan
from .api import ApiError, _body, error


def answer_error(request: Request, exc: WeekError) -> JSONResponse:
    return error(409, "changed" if isinstance(exc, Changed) else "refused", str(exc))


def state(request: Request) -> JSONResponse:
    app = request.app.state
    return JSONResponse(plan.read(app.root, app.today()))


async def check(request: Request) -> JSONResponse:
    data = await _body(request)
    kinds = {"version": str, "line": int, "raw": str, "done": bool}
    if set(data) != set(kinds) or not all(type(data[k]) is kind for k, kind in kinds.items()):
        raise ApiError(422, "invalid", f"This needs exactly: {', '.join(kinds)}.")

    def work():
        app = request.app.state
        return JSONResponse(plan.tick(app.root, *(data[k] for k in kinds), today=app.today()))

    return await run_in_threadpool(work)

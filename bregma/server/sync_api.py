"""The /api/v1/sync handlers: the state, starting a sync, answers to open questions."""

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..tasks.merge import BOTH, HERE, THERE
from .api import ApiError, _body


def _invalid(words: str) -> ApiError:
    return ApiError(422, "invalid", words)


def state(request: Request) -> JSONResponse:
    return JSONResponse(request.app.state.sync.state())


async def start(request: Request) -> JSONResponse:
    data = await _body(request)
    if set(data) != {"asked"} or not isinstance(data["asked"], bool):
        raise _invalid("asked must be true or false.")

    def work():
        request.app.state.sync.start(data["asked"])
        return state(request)

    return await run_in_threadpool(work)


async def answer(request: Request) -> JSONResponse:
    data = await _body(request)
    given = data.get("answers")
    if set(data) != {"answers"} or not isinstance(given, list) or not given:
        raise _invalid("answers must be a list.")

    def work():
        syncer = request.app.state.sync
        open_now = {q["id"]: q for q in syncer.state()["questions"]}
        taken = {}
        for one in given:
            if not isinstance(one, dict) or set(one) != {"id", "take"} or not isinstance(one["id"], str):
                raise _invalid("An answer needs an id and what to take.")
            question = open_now.get(one["id"])
            if question is None:
                raise ApiError(409, "changed", "This question is no longer open. Look at the new ones.")
            if one["take"] not in ((HERE, THERE, BOTH) if question["both"] else (HERE, THERE)):
                raise _invalid("take must be here or there, and both only for a note.")
            taken[one["id"]] = one["take"]
        syncer.answer(taken)
        return state(request)

    return await run_in_threadpool(work)

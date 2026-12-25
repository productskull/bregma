"""The /api/v1 handlers. The request checks in `app` have already run; these need a session."""

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import __version__, store, tasks, theme, workspace

MAX_BODY = 1024 * 1024


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def bootstrap(request: Request) -> JSONResponse:
    root = request.app.state.root
    settings = workspace.load(root)
    return JSONResponse(
        {
            "app": {"version": __version__},
            "token": request.state.token,
            "workspace": {
                "name": settings.name,
                "path": str(root),
                "folders": [
                    {"key": f.key, "path": f.path, "exists": f.exists} for f in settings.folders.values()
                ],
            },
            "theme": settings.theme.settings(),
            "options": theme.options(),
            "problems": settings.problems,
        }
    )


def tasks_summary(request: Request) -> JSONResponse:
    root = request.app.state.root
    settings = workspace.load(root)
    folder = settings.folders["tasks"]
    numbers = tasks.summary(root, folder.real, settings.fields, request.app.state.today())
    return JSONResponse({"folder": {"path": folder.path, "exists": folder.exists}, **numbers})


async def _body(request: Request) -> dict:
    """The posted object. The size is counted while it arrives, whatever Content-Length says."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise ApiError(415, "not_json", "Send the change as application/json.")
    too_large = ApiError(413, "too_large", "That is more than 1 MB.")
    length = request.headers.get("content-length", "")
    if length.isascii() and length.isdigit() and int(length) > MAX_BODY:
        raise too_large
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise too_large
    try:
        data = store.loads(bytes(raw))
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ApiError(400, "bad_request", "The request is not a JSON object.")
    return data


async def put_theme(request: Request) -> JSONResponse:
    posted = await _body(request)
    try:
        saved = await run_in_threadpool(workspace.save_theme, request.app.state.root, posted)
    except theme.ThemeError as err:
        raise ApiError(422, "invalid", str(err)) from err
    except store.Damaged as err:
        raise ApiError(409, "damaged", str(err)) from err
    return JSONResponse(saved)

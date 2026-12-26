"""The app: routes, static files, request checks and headers.

Access is local only. Every answer, errors included, passes through `Checks`: the Host header must
be on the allow-list (stops DNS rebinding), requests from another site or port are refused, and
the strict headers are added. A sign-in link is swapped for a signed cookie (`signin`); every
/api call needs it, and every write needs the form token too.
"""

import datetime as dt
import hmac
import logging
from collections.abc import Callable
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

from .. import briefs, store, streak, sync, tasks, tools, wiki, workspace
from . import (
    api,
    briefs_api,
    running,
    signin,
    status_api,
    sync_api,
    tasks_api,
    tools_api,
    update_api,
    wiki_api,
)

WEB = Path(__file__).resolve().parent.parent / "web"
PAGES = ("/", "/tasks", "/settings", "/settings/status", "/wiki", "/wiki/pages", "/tools")
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
)
HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
}
TYPES = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".json": "application/json",
    ".map": "application/json",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".txt": "text/plain",
    ".md": "text/plain",
}
# no inline script or style: the same-origin page moves on by itself, and the strict cookie is
# sent with that move even when the sign-in address was opened by another program
SIGNED_IN = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="0; url=/">
<title>Signed in</title>
<link rel="stylesheet" href="/theme.css">
<link rel="stylesheet" href="/signed-out.css">
</head>
<body><main><h1>Signed in</h1><p><a href="/">Open Bregma</a></p></main></body>
</html>
"""
log = logging.getLogger("uvicorn.error")


def _is_api(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


class Checks:
    """The checks before any route, and the headers on the way out."""

    def __init__(self, app, hosts: frozenset[str]):
        self.app, self.hosts = app, hosts

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        path, started = scope["path"], False

        async def out(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers.update(HEADERS)
                if path.startswith(tools_api.FRAME) and message["status"] == 200:
                    headers.update(tools_api.FRAME_HEADERS)
                headers.setdefault("Cache-Control", "no-store")
            await send(message)

        refusal = self._refusal(scope["method"], Headers(scope=scope))
        try:
            if refusal:
                status, code, words = refusal
                answer = api.error(status, code, words) if _is_api(path) else PlainTextResponse(words, status)
                return await answer(scope, receive, out)
            await self.app(scope, receive, out)
        except Exception:
            log.exception("request failed")
            if started:
                raise
            words = "Something went wrong. Nothing more is known here."
            answer = api.error(500, "failed", words) if _is_api(path) else PlainTextResponse(words, 500)
            await answer(scope, receive, out)

    def _refusal(self, method: str, headers: Headers) -> tuple[int, str, str] | None:
        host = headers.get("host", "").lower()
        if host not in self.hosts:
            return 421, "wrong_host", "This address is not one Bregma serves."
        foreign = 403, "refused", "This request came from another site and was refused."
        if signin.other_origin(method, headers):
            return foreign
        origin = headers.get("origin")
        own = {f"http://{h}" for h in self.hosts}
        if method not in ("GET", "HEAD") and origin is not None and origin.lower() not in own:
            return foreign
        return None


def session(request: Request) -> str | None:
    state = request.app.state
    return signin.session_id(state.secret.key(), request.cookies.get(state.cookie))


def _signed_in_api(handler: Callable, write: bool = False) -> Callable:
    """Checks the cookie, and on writes the form token, before the handler runs."""

    def check(request: Request) -> None:
        sid = session(request)
        if sid is None:
            raise api.ApiError(401, "signed_out", "You are not signed in. Run bregma open.")
        request.state.token = signin.csrf(request.app.state.secret.key(), sid)
        if write:
            sent = request.headers.get("x-bregma-token", "")
            if not hmac.compare_digest(sent.encode(), request.state.token.encode()):
                raise api.ApiError(403, "refused", "The form token is missing or wrong. Reload the page.")

    if write:

        async def endpoint(request: Request):
            check(request)
            path = request.url.path
            changes_tasks = (
                path.startswith(("/api/v1/tasks", "/api/v1/undo")) and path != "/api/v1/tasks/order"
            )
            days = request.app.state.root, request.app.state.today()
            if changes_tasks:
                await run_in_threadpool(streak.touch, *days)
            answer = await handler(request)
            if changes_tasks:
                await run_in_threadpool(streak.touch, *days)
            if answer.status_code < 400 and not path.startswith(("/api/v1/sync", "/api/v1/update")):
                await run_in_threadpool(request.app.state.sync.touch)
            return answer

    else:

        def endpoint(request: Request):
            check(request)
            return handler(request)

    return endpoint


def _file(web: Path, folder: str, name: str) -> Path | None:
    """A file under `web/folder`: no dot names, nothing that leads outside, links included."""
    parts = name.split("/")
    if "\\" in name or "\0" in name or any(not p or p.startswith(".") for p in parts):
        return None
    try:
        base = (web.resolve() / folder) if folder else web.resolve()
        path = base.joinpath(*parts).resolve(strict=True)
        return path if path.is_relative_to(base) and path.is_file() else None
    except (OSError, ValueError, RuntimeError):
        return None


def _static(web: Path, folder: str, name: str, status: int = 200) -> Response:
    path = _file(web, folder, name)
    if path is None:
        return PlainTextResponse("No such file.", 404)
    kind = TYPES.get(path.suffix.lower(), "application/octet-stream")
    return Response(path.read_bytes(), status, {"Cache-Control": "no-cache"}, media_type=kind)


def _page(request: Request, name: str, status: int) -> Response:
    web: Path = request.app.state.web
    if _file(web, "", name) is None:
        if status == 401:
            return PlainTextResponse("You are not signed in. Run bregma open.", 401)
        return PlainTextResponse("The interface is not built. Run bregma open again.", 500)
    resp = _static(web, "", name, status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def page(request: Request) -> Response:
    if session(request) is None:
        return _page(request, "signed-out.html", 401)
    path = request.url.path
    return _page(
        request, "index.html", 200 if path in PAGES or path.startswith(("/wiki/pages/", "/tools/")) else 404
    )


def tool_page(request: Request) -> Response:
    if session(request) is None:
        return PlainTextResponse("You are not signed in. Run bregma open.", 401)
    if request.headers.get("sec-fetch-dest", "iframe") != "iframe":
        return PlainTextResponse("This page only works inside Bregma.", 403)
    try:
        return tools_api.framed(request)
    except tools.ToolError as err:
        return PlainTextResponse(str(err), 409)


def public_file(request: Request) -> Response:
    return _static(request.app.state.web, "", request.url.path.lstrip("/"))


def asset(request: Request) -> Response:
    folder = request.url.path.split("/")[1]
    return _static(request.app.state.web, folder, request.path_params["name"])


def theme_css(request: Request) -> Response:
    css = workspace.load(request.app.state.root).theme.css()
    return Response(css, media_type="text/css")


async def login(request: Request) -> Response:
    """Swap a sign-in link for the cookie. Each link works once."""
    state = request.app.state
    if request.method != "GET":  # HEAD must not use up the link
        raise HTTPException(405)
    key = state.secret.key()
    if not state.links.accept(key, request.query_params.get("token", "")):
        return _page(request, "signed-out.html", 401)
    resp = HTMLResponse(SIGNED_IN)
    resp.set_cookie(
        state.cookie,
        signin.new_cookie(key),
        max_age=signin.MAX_AGE,
        httponly=True,
        samesite="strict",
        path="/",
    )
    return resp


def hello(request: Request) -> Response:
    """The answer to the CLI's challenge. Nothing is shown; only this server can make it."""
    state = request.app.state
    c = request.query_params.get("c", "")
    if not 16 <= len(c) <= 100:
        return PlainTextResponse("", 400)
    return PlainTextResponse(signin.hello(state.secret.key(), c, state.port, state.links.server))


def _http_error(request: Request, exc: HTTPException) -> Response:
    """Unknown addresses and wrong methods."""
    path = request.url.path
    if exc.status_code == 405:
        code, words = "not_allowed", "That method is not allowed here."
    else:
        code, words = "not_found", "There is nothing at this address."
    if _is_api(path):
        if session(request) is None:
            return api.error(401, "signed_out", "You are not signed in. Run bregma open.")
        return api.error(exc.status_code, code, words)
    static = path.startswith(("/assets/", "/fonts/"))
    if exc.status_code == 404 and request.method in ("GET", "HEAD") and not static:
        return page(request)  # the UI says "Page not found"
    return PlainTextResponse(words, exc.status_code, exc.headers)


def _api_error(request: Request, exc: api.ApiError) -> Response:
    return api.error(exc.status, exc.code, exc.message)


def _workspace_routes() -> list[Route]:
    def read(path: str, handler: Callable) -> Route:
        return Route(f"/api/v1{path}", _signed_in_api(handler))

    def write(method: str, path: str, handler: Callable) -> Route:
        return Route(f"/api/v1{path}", _signed_in_api(handler, write=True), methods=[method])

    return [
        read("/tasks/summary", tasks_api.tasks_summary),
        read("/tasks", tasks_api.task_list),
        write("POST", "/tasks", tasks_api.task_create),
        write("PUT", "/tasks/order", tasks_api.order_put),
        read("/tasks/{name}", tasks_api.task_get),
        write("PATCH", "/tasks/{name}", tasks_api.task_change),
        write("POST", "/tasks/{name}/check", tasks_api.task_check),
        write("POST", "/undo/{id}", tasks_api.undo),
        read("/views", tasks_api.views_get),
        write("PUT", "/views", tasks_api.views_put),
        read("/briefs", briefs_api.state),
        write("POST", "/briefs/today", briefs_api.today),
        read("/briefs/{name}", briefs_api.one),
        write("POST", "/briefs/{name}", briefs_api.make),
        read("/status", status_api.state),
        read("/setup", update_api.setup_state),
        write("POST", "/update/check", update_api.check),
        read("/sync", sync_api.state),
        write("POST", "/sync", sync_api.start),
        write("POST", "/sync/answers", sync_api.answer),
        read("/wiki", wiki_api.state),
        write("POST", "/wiki/run", wiki_api.run),
        write("POST", "/wiki/add", wiki_api.add),
        write("POST", "/wiki/correct", wiki_api.correct),
        read("/wiki/feed", wiki_api.entries),
        write("POST", "/wiki/feed/{id}/undo", wiki_api.undo),
        write("POST", "/wiki/feed/{id}/settle", wiki_api.settle),
        write("POST", "/wiki/feed/{id}/place", wiki_api.take_place),
        write("POST", "/wiki/feed/{id}/gone", wiki_api.gone),
        write("POST", "/wiki/feed/{id}/again", wiki_api.again),
        read("/wiki/pages", wiki_api.pages),
        read("/wiki/page", wiki_api.page),
        read("/wiki/source", wiki_api.source),
        read("/tools", tools_api.state),
        read("/tools/{id}/data", tools_api.data),
        write("POST", "/tools/{id}/run", tools_api.run),
        write("POST", "/tools/{id}/allow", tools_api.allow),
    ]


def _task_error(request: Request, exc: tasks.TaskError) -> Response:
    words = str(exc)
    if isinstance(exc, tasks.Changed):
        body = {"error": {"code": "changed", "message": words}}
        if request.url.path.startswith("/api/v1/tasks"):
            body["task"] = exc.task.json(full=True) if exc.task else None
        return JSONResponse(body, status_code=409)
    for kind, status, code in (
        (tasks.Missing, 404, "not_found"),
        (tasks.Gone, 410, "gone"),
        (tasks.Invalid, 422, "invalid"),
        (tasks.NotEditable, 422, "invalid"),
    ):
        if isinstance(exc, kind):
            return api.error(status, code, words)
    raise exc


def _damaged(request: Request, exc: store.Damaged) -> Response:
    return api.error(409, "damaged", str(exc))


def create_app(
    root: Path,
    *,
    port: int = 8800,
    web: Path = WEB,
    today: Callable[[], dt.date] = dt.date.today,
) -> Starlette:
    """The app for one workspace, served on 127.0.0.1:`port`. Writes nothing in the workspace."""
    root = Path(root).resolve()
    routes = [
        Route("/api/v1/bootstrap", _signed_in_api(api.bootstrap)),
        *_workspace_routes(),
        Route("/api/v1/theme", _signed_in_api(api.put_theme, write=True), methods=["PUT"]),
        Route("/login", login),
        Route("/hello", hello),
        Route("/theme.css", theme_css),
        Route("/signed-out.css", public_file),
        Route("/favicon.svg", public_file),
        Route("/assets/{name:path}", asset),
        Route("/fonts/{name:path}", asset),
        *[Route(p, page) for p in PAGES],
        Route("/wiki/pages/{path:path}", page),
        Route("/tools/{id}", page),
        Route(tools_api.FRAME + "{id}", tool_page),
    ]
    hosts = frozenset({f"127.0.0.1:{port}", f"localhost:{port}"})
    app = Starlette(
        routes=routes,
        middleware=[Middleware(Checks, hosts=hosts)],
        exception_handlers={
            HTTPException: _http_error,
            api.ApiError: _api_error,
            tasks.TaskError: _task_error,
            store.Damaged: _damaged,
            briefs.BriefError: briefs_api.answer_error,
            wiki.WikiError: wiki_api.answer_error,
            tools.ToolError: tools_api.answer_error,
        },
    )
    app.router.redirect_slashes = False
    app.state.root, app.state.port, app.state.web, app.state.today = root, port, Path(web), today
    app.state.secret = signin.Secret(store.state_dir(root))
    app.state.links = signin.Links(port)
    app.state.undo = tasks.Journal()
    app.state.code = running.Code()
    app.state.sync = sync.Syncer(root)
    app.state.briefs = briefs_api.Starter(root)
    app.state.wiki = wiki_api.Starter(root)
    app.state.cookie = signin.cookie_name(root)
    return app

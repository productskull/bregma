"""Starting the server and finding one that already runs.

A running server writes `web.json` (pid, port, its per-process id; mode 600) into the workspace's
state folder and removes it when it stops. It counts as running only when that process is alive
and the listener on the port answers the `/hello` challenge with the secret, that port and that
id: after a crash, a reused pid and another program on the port get no sign-in link. No daemon:
the server is a foreground process that Ctrl-C stops.
"""

import hmac
import json
import os
import secrets
import socket
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

import uvicorn

from .. import store
from . import signin

STATE_FILE = "web.json"
FIRST_PORT, TRIES = 8800, 20


def _answers(port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OverflowError):
        return True
    return True


def _no_redirects():
    class Refuse(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    return urllib.request.build_opener(Refuse, urllib.request.ProxyHandler({}))


def challenge(state: Path, port: int, server: str, timeout: float = 2.0) -> bool:
    """True only when the listener on `port` is this workspace's server with id `server`."""
    key = signin.read(Path(state) / signin.SECRET_FILE)
    c = secrets.token_urlsafe(24)
    try:
        with _no_redirects().open(f"http://127.0.0.1:{port}/hello?c={c}", timeout=timeout) as resp:
            answer = resp.read(200).decode("ascii", "replace").strip()
    except (OSError, urllib.error.URLError, ValueError):
        return False
    return hmac.compare_digest(answer.encode(), signin.hello(key, c, port, server).encode())


def running(state: Path) -> dict | None:
    """{pid, port, server} of the server for this workspace, or None."""
    try:
        data = json.loads((Path(state) / STATE_FILE).read_text("utf-8"))
        pid, port, server = int(data["pid"]), int(data["port"]), str(data["server"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if pid <= 0 or not 0 < port < 65536 or not server or not _alive(pid) or not _answers(port):
        return None
    if not challenge(state, port, server):
        return None
    return {"pid": pid, "port": port, "server": server}


def bind(port: int | None = None) -> socket.socket:
    """A bound socket on 127.0.0.1: the given port, or the first free one from 8800. Holding it
    from here on means no other program can take the port before the server listens."""
    for candidate in [port] if port else range(FIRST_PORT, FIRST_PORT + TRIES):
        if _answers(candidate, 0.2):
            continue
        sock = socket.socket()
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # a quick restart
        try:
            sock.bind(("127.0.0.1", candidate))
        except OSError:
            sock.close()
            continue
        return sock
    if port:
        raise OSError(f"port {port} is in use.")
    raise OSError(f"no free port from {FIRST_PORT} to {FIRST_PORT + TRIES - 1}.")


def link(state: Path, live: dict) -> str:
    """A new sign-in address for one running server (two minutes, once)."""
    key = signin.read(Path(state) / signin.SECRET_FILE)
    port = live["port"]
    return f"http://127.0.0.1:{port}/login?token={signin.new_link(key, port, live['server'])}"


def task_page(live: dict, name: str) -> str:
    """The address of a task, for a browser that is signed in."""
    return f"http://127.0.0.1:{live['port']}/tasks?{urllib.parse.urlencode({'view': 'all', 'task': name})}"


def view_page(live: dict, view: str) -> str:
    return f"http://127.0.0.1:{live['port']}/tasks?{urllib.parse.urlencode({'view': view})}"


def _write_state(state: Path, port: int, server: str) -> None:
    with store.open_dir(state) as fd:
        store.write_atomic(fd, STATE_FILE, store.dumps({"pid": os.getpid(), "port": port, "server": server}))


def _clear_state(state: Path) -> None:
    path = Path(state) / STATE_FILE
    try:
        if json.loads(path.read_text("utf-8")).get("pid") == os.getpid():
            path.unlink()
    except (OSError, ValueError, AttributeError):
        pass


def run(state: Path, app, sock: socket.socket, ready: Callable[[], None]) -> None:
    """Serve in the foreground; `ready` is called once the server listens."""
    port = sock.getsockname()[1]

    class Server(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started:
                _write_state(state, port, app.state.links.server)
                ready()

        async def shutdown(self, sockets=None):
            _clear_state(state)  # here, because uvicorn raises the signal again afterwards
            await super().shutdown(sockets=sockets)

    # no access log: a line per request is never written
    config = uvicorn.Config(
        app,
        log_level="warning",
        access_log=False,
        server_header=False,
        proxy_headers=False,
        ws="none",
        timeout_graceful_shutdown=2,
    )
    try:
        Server(config).run(sockets=[sock])
    finally:
        _clear_state(state)
        sock.close()

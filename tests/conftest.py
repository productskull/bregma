import datetime as dt
import json

import pytest
from starlette.testclient import TestClient

from bregma.server import signin
from bregma.server.app import create_app
from bregma.setup import system

PORT = 8800
BASE = f"http://127.0.0.1:{PORT}"
TODAY = dt.date(2030, 3, 10)


@pytest.fixture(autouse=True)
def state_home(tmp_path, monkeypatch):
    """No test ever touches the real ~/.bregma."""
    path = tmp_path / "state"
    monkeypatch.setenv("BREGMA_STATE_DIR", str(path))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("BREGMA_WORKSPACE", raising=False)
    return path


@pytest.fixture(autouse=True)
def nobody(monkeypatch):
    """No test sees who uses this computer."""
    monkeypatch.setattr(system, "person", lambda: "")
    monkeypatch.setattr(system, "language", lambda known: "en")
    monkeypatch.setattr(system, "time_zone", lambda: "Europe/Oslo")


@pytest.fixture
def garden(tmp_path):
    root = tmp_path / "garden"
    (root / "tasks").mkdir(parents=True)
    return root.resolve()


@pytest.fixture
def web(tmp_path):
    """A tiny stand-in for the built UI."""
    path = tmp_path / "web"
    (path / "assets").mkdir(parents=True)
    (path / "fonts").mkdir()
    (path / "index.html").write_text("<!doctype html>app shell")
    (path / "signed-out.html").write_text("<!doctype html>please sign in")
    (path / "signed-out.css").write_text("body{}")
    (path / "favicon.svg").write_text("<svg/>")
    (path / "assets" / "main-abc123.js").write_text("export {}")
    (path / "assets" / "main-abc123.css").write_text("main{}")
    (path / "fonts" / "leaf.woff2").write_bytes(b"wOF2")
    return path


@pytest.fixture
def app(garden, web):
    return create_app(garden, web=web, port=PORT, today=lambda: TODAY)


@pytest.fixture
def anon(app):
    """A browser that has not signed in."""
    with TestClient(app, base_url=BASE, follow_redirects=False) as client:
        yield client


@pytest.fixture
def client(app, anon):
    """A signed-in browser, with the form token at hand."""
    state = app.state
    token = signin.new_link(state.secret.key(), PORT, state.links.server)
    assert anon.get(f"/login?token={token}").status_code == 200
    anon.token = anon.get("/api/v1/bootstrap").json()["token"]
    return anon


@pytest.fixture
def put_theme(client):
    def send(body=None, **headers):
        look = {"base": "teal", "hue": None, "mode": "dark", "density": "compact", "zoom": 110}
        content = body if isinstance(body, (bytes, str)) else json.dumps({**look, **(body or {})})
        sent = {"X-Bregma-Token": client.token, "Content-Type": "application/json", **headers}
        return client.put("/api/v1/theme", content=content, headers=sent)

    return send


def write_settings(root, data):
    folder = root / ".bregma"
    folder.mkdir(exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data)
    (folder / "workspace.json").write_text(text)


def snapshot(root):
    return sorted((str(p.relative_to(root)), p.lstat().st_mtime_ns) for p in [root, *root.rglob("*")])

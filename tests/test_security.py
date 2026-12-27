"""The server side of the rules in section 7 of the spec."""

import ast
import json
import stat
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import pytest
from conftest import BASE, PORT, write_settings
from starlette.testclient import TestClient

from bregma import cli, store, theme
from bregma.server import launch, signin
from bregma.server.app import create_app

PACKAGE = Path(__file__).resolve().parent.parent / "bregma"


def link(app, **kw):
    return signin.new_link(app.state.secret.key(), PORT, app.state.links.server, **kw)


def test_the_server_binds_this_computer_only():
    sock = launch.bind()
    try:
        assert sock.getsockname()[0] == "127.0.0.1"
    finally:
        sock.close()


def test_there_is_no_option_to_listen_elsewhere(capsys):
    with pytest.raises(SystemExit):
        cli.main(["serve", ".", "--host", "0.0.0.0"])


def test_an_unknown_host_is_turned_away(client):
    for host in ["example.test:8800", "127.0.0.1", "127.0.0.1:9999", "[::1]:8800"]:
        answer = client.get("/api/v1/bootstrap", headers={"Host": host})
        assert answer.status_code == 421
        assert answer.json()["error"]["code"] == "wrong_host"


def test_localhost_is_an_allowed_name(anon):
    assert anon.get("/theme.css", headers={"Host": f"localhost:{PORT}"}).status_code == 200


def test_a_sign_in_link_works_once_and_sets_a_strict_cookie(app, anon):
    token = link(app)
    first = anon.get(f"/login?token={token}")
    assert first.status_code == 200
    assert 'content="0; url=/"' in first.text
    assert "<script" not in first.text and "<style" not in first.text
    cookie = first.headers["set-cookie"].lower()
    for part in ("httponly", "samesite=strict", "max-age=2592000", "path=/", app.state.cookie.lower()):
        assert part in cookie
    assert anon.get("/").text.endswith("app shell")
    anon.cookies.clear()
    again = anon.get(f"/login?token={token}")
    assert again.status_code == 401
    assert "set-cookie" not in again.headers


def test_an_old_or_far_future_link_is_refused(app, anon):
    for age in [-121, 3600]:
        token = link(app, now=time.time() + age)
        assert anon.get(f"/login?token={token}").status_code == 401


def test_a_link_for_another_server_is_refused(app, anon):
    other = signin.new_link(app.state.secret.key(), PORT, "another-process")
    assert anon.get(f"/login?token={other}").status_code == 401


def test_a_head_request_does_not_use_up_the_link(app, anon):
    token = link(app)
    assert anon.head(f"/login?token={token}").status_code == 405
    assert anon.get(f"/login?token={token}").status_code == 200


def test_signing_out_ends_every_session_at_once(client, garden):
    assert client.get("/api/v1/bootstrap").status_code == 200
    assert cli.main(["sign-out", str(garden)]) == 0
    assert client.get("/api/v1/bootstrap").status_code == 401


def test_a_made_up_cookie_does_not_sign_in(app, anon):
    for value in ["", "nonsense", "v1.²³.a.b", "v1.1.a.b"]:
        header = {"Cookie": f"{app.state.cookie}={value}".encode()}
        assert anon.get("/api/v1/bootstrap", headers=header).status_code == 401


def test_the_secret_is_owner_only_and_outside_the_workspace(app, garden, state_home):
    app.state.secret.key()
    files = list(state_home.rglob("web-secret"))
    assert len(files) == 1
    assert stat.S_IMODE(files[0].stat().st_mode) == 0o600
    assert stat.S_IMODE(files[0].parent.stat().st_mode) == 0o700
    assert not list(garden.rglob("web-secret"))


@pytest.mark.parametrize("damage", ["link", "readable"])
def test_a_secret_that_cannot_be_trusted_is_replaced(app, tmp_path, damage):
    key = app.state.secret.key()
    path = app.state.secret.path
    if damage == "link":
        planted = tmp_path / "planted"
        planted.write_text("00" * 32)
        path.unlink()
        path.symlink_to(planted)
    else:
        path.chmod(0o644)
    assert app.state.secret.key() not in (key, bytes(32))
    assert not path.is_symlink()


def test_no_link_is_made_for_a_program_that_cannot_prove_itself(app, anon):
    good = anon.get("/hello?c=" + "c" * 24).text
    assert good == signin.hello(app.state.secret.key(), "c" * 24, PORT, app.state.links.server)
    assert anon.get("/hello?c=short").status_code == 400
    state = store.state_dir(app.state.root)
    assert not launch.challenge(state, 1, app.state.links.server, timeout=0.2)


def test_requests_from_other_sites_and_ports_are_refused(client):
    for site, mode, status in [
        ("same-site", "cors", 403),
        ("cross-site", "cors", 403),
        ("same-site", "navigate", 403),
        ("cross-site", "navigate", 200),
        ("same-origin", "cors", 200),
        ("none", "navigate", 200),
    ]:
        headers = {"Sec-Fetch-Site": site, "Sec-Fetch-Mode": mode}
        assert client.get("/api/v1/bootstrap", headers=headers).status_code == status


def test_a_write_with_a_foreign_origin_is_refused(put_theme, garden):
    for origin in ["null", "http://127.0.0.1:3000", "https://example.test"]:
        answer = put_theme(Origin=origin)
        assert answer.json()["error"]["code"] == "refused"
        assert not (garden / ".bregma").exists()


def test_a_write_from_the_own_origin_is_accepted(put_theme):
    assert put_theme(Origin=BASE).status_code == 200


def test_no_cors_headers_are_ever_sent(client):
    answer = client.options("/api/v1/theme", headers={"Origin": BASE})
    assert answer.status_code == 405
    assert not [h for h in answer.headers if h.startswith("access-control")]


def test_a_write_without_the_form_token_is_refused(put_theme, garden):
    for token in ["", "wrong", "é"]:
        answer = put_theme(**{"X-Bregma-Token": token.encode("latin-1")})
        assert answer.status_code == 403
        assert not (garden / ".bregma").exists()


def test_every_answer_carries_the_strict_headers(anon):
    for path, headers in [
        ("/", {}),
        ("/api/v1/bootstrap", {}),
        ("/api/v1/nothing", {}),
        ("/assets/main-abc123.js", {}),
        ("/theme.css", {}),
        ("/login?token=no", {}),
        ("/", {"Host": "example.test"}),
        ("/", {"Sec-Fetch-Site": "same-site"}),
    ]:
        got = anon.get(path, headers=headers).headers
        csp = got["content-security-policy"]
        assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp
        assert "unsafe" not in csp and "data:" not in csp
        assert got["x-content-type-options"] == "nosniff"
        assert got["x-frame-options"] == "DENY"
        assert got["referrer-policy"] == "same-origin"
        assert got["cross-origin-resource-policy"] == "same-origin"
        assert got["cross-origin-opener-policy"] == "same-origin"
        assert got["cache-control"] in ("no-store", "no-cache")


def test_what_the_sign_in_page_needs_is_reachable_without_a_session(anon):
    for path in ["/signed-out.css", "/favicon.svg", "/theme.css", "/fonts/leaf.woff2"]:
        assert anon.get(path).status_code == 200


def test_pages_without_a_session_give_the_sign_in_page(anon):
    for path in ["/", "/tasks", "/settings", "/nowhere", "/index.html", "/signed-out.html"]:
        answer = anon.get(path)
        assert answer.status_code == 401
        assert answer.text.endswith("please sign in")


def test_pages_with_a_session_give_the_app_and_unknown_addresses_are_404(client):
    for path in ("/", "/tasks", "/settings", "/settings/status"):
        assert client.get(path).status_code == 200
    answer = client.get("/nowhere")
    assert answer.status_code == 404 and answer.text.endswith("app shell")


def test_static_files_have_the_right_type(anon):
    for path, kind in [
        ("/assets/main-abc123.js", "text/javascript"),
        ("/assets/main-abc123.css", "text/css"),
        ("/fonts/leaf.woff2", "font/woff2"),
        ("/favicon.svg", "image/svg+xml"),
    ]:
        assert anon.get(path).headers["content-type"].startswith(kind)


def test_the_icon_of_the_tab_has_the_accent_of_the_workspace(anon, web):
    (web / "favicon.svg").write_text(f"<svg>{' '.join(theme.LOGO)}</svg>")
    answer = anon.get("/favicon.svg")
    look = theme.resolve()
    assert answer.text == f"<svg>{look.light['accent']} {look.dark['accent']}</svg>"
    assert answer.headers["cache-control"] == "no-cache"
    (web / "favicon.svg").unlink()
    assert anon.get("/favicon.svg").status_code == 404


def test_static_paths_cannot_leave_their_folder(anon, web, tmp_path):
    (tmp_path / "private.txt").write_text("private")
    (web / "assets" / "out.txt").symlink_to(tmp_path / "private.txt")
    for path in (
        "/assets/out.txt",
        "/assets/%2e%2e/index.html",
        "/assets/%2e%2e%2f%2e%2e%2fprivate.txt",
        "/assets//etc/hosts",
        "/fonts/..%5cindex.html",
        "/assets/%00",
    ):
        answer = anon.get(path)
        assert answer.status_code == 404, path
        assert "private" not in answer.text and "app shell" not in answer.text


@pytest.mark.parametrize("target", ["outside", "inside"])
def test_a_linked_settings_folder_is_refused(put_theme, client, garden, tmp_path, target):
    real = (tmp_path if target == "outside" else garden) / "elsewhere"
    real.mkdir()
    (garden / ".bregma").symlink_to(real)
    answer = put_theme()
    assert answer.status_code == 409 and ".bregma" in answer.json()["error"]["message"]
    assert not list(real.iterdir())
    assert client.get("/api/v1/bootstrap").json()["problems"]


def test_a_linked_settings_file_is_neither_read_nor_overwritten(put_theme, garden, tmp_path):
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"name": "Stolen"}))
    (garden / ".bregma").mkdir()
    (garden / ".bregma" / "workspace.json").symlink_to(other)
    assert put_theme().status_code == 409
    assert json.loads(other.read_text()) == {"name": "Stolen"}


def test_a_crash_while_saving_leaves_the_old_file(garden, monkeypatch):
    write_settings(garden, {"name": "Old"})

    def boom(*args, **kwargs):
        raise OSError("disk gone")

    monkeypatch.setattr(store.os, "replace", boom)
    with pytest.raises(OSError):
        store.update_settings(garden, lambda data: data.update(name="New"))
    assert store.read_settings(garden) == ({"name": "Old"}, None)
    assert [p.name for p in (garden / ".bregma").iterdir()] == ["workspace.json"]


def test_an_unexpected_error_tells_nothing(garden, web):
    def broken():
        raise RuntimeError("secret detail")

    app = create_app(garden, web=web, today=broken)
    with TestClient(app, base_url=BASE) as browser:
        browser.get(f"/login?token={link(app)}")
        answer = browser.get("/api/v1/tasks/summary")
    assert answer.status_code == 500
    assert answer.json()["error"]["code"] == "failed"
    assert "secret detail" not in answer.text
    assert "content-security-policy" in answer.headers


def test_nothing_leaves_this_computer():
    """Rule 11: only the launcher talks over the network, and only to 127.0.0.1, the command that
    sends the summary, only to the two chats, and the check for a newer version, only to PyPI."""
    network = {"urllib", "http", "socket", "httpx", "requests", "ftplib", "smtplib", "xmlrpc", "asyncio"}
    for path in PACKAGE.rglob("*.py"):
        source = path.read_text()
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add(node.module.split(".")[0])
        if path.name == "launch.py":
            urls = [part.split("/")[0] for part in source.split("http://")[1:]]
            assert urls and all(u.startswith("127.0.0.1:") for u in urls)
        elif path.relative_to(PACKAGE).as_posix() == "chat/send.py":
            urls = {part.split("/")[0] for part in source.split("https://")[1:]}
            assert urls == {"discord.com", "hooks.slack.com"} and "http://" not in source
        elif path.relative_to(PACKAGE).as_posix() == "update/pypi.py":
            urls = [part.split('"')[0] for part in source.split("https://")[1:]]
            assert urls == ["pypi.org/pypi/bregma/json", "github.com/productskull/bregma/releases"]
            assert (
                "http://" not in source and source.count("Request(ADDRESS,") == source.count("Request(") == 1
            )
        else:
            assert not imported & network, f"{path.name} imports {imported & network}"


def test_the_server_has_only_the_agreed_runtime_packages():
    project = tomllib.loads((PACKAGE.parent / "pyproject.toml").read_text())["project"]
    assert sorted(d.split(">")[0] for d in project["dependencies"]) == ["starlette", "uvicorn"]


def test_writes_stay_in_the_settings_tasks_and_archive_folders(client, garden):
    """Rule 8 with tasks: everything a write call can do, and nothing else is touched."""
    (garden / "notes").mkdir()
    (garden / "notes" / "keep.md").write_text("---\ntitle: Keep\n---\n")
    headers = {"X-Bregma-Token": client.token}

    def send(method, path, body):
        return client.request(method, f"/api/v1{path}", json=body, headers=headers)

    task = send("POST", "/tasks", {"title": "Rake"}).json()["task"]
    send("PUT", "/tasks/order", {"name": task["name"], "above": [], "before": None})
    send("PUT", "/views", {"version": "default", "views": []})
    send("PATCH", "/tasks/rake.md", {"version": task["version"], "set": {"status": "done"}})
    assert send("PATCH", "/tasks/keep.md", {"version": "x", "set": {"title": "No"}}).status_code == 409
    written = sorted(str(p.relative_to(garden)) for p in garden.rglob("*") if p.is_file())
    assert written == [".bregma/order.json", ".bregma/views.json", "notes/keep.md", "tasks/archive/rake.md"]
    assert (garden / "notes" / "keep.md").read_text() == "---\ntitle: Keep\n---\n"


def test_other_programs_are_started_in_known_places_only():
    """Rules 11 and 13: the UI build, git, what the status check watches, a password or token,
    Claude Code for the wiki, and its run, what setup asks the system for (a name and a
    language), and tools a person has allowed, with the one command that starts them,
    the browser for a still image, and uv for an update, which only the command starts."""
    found = {str(p.relative_to(PACKAGE)) for p in PACKAGE.rglob("*.py") if "subprocess" in p.read_text()}
    assert found == {
        "build.py", "sync/git.py", "status/watch.py", "secret.py", "setup/system.py", "engine.py",
        "background.py", "tools/run.py", "tools/scaffold.py", "chat/still.py", "server/tools_api.py",
        "update/cli.py",
    }  # fmt: skip


def test_the_server_can_ask_for_a_newer_version_but_never_install_one():
    """Rule 11. Loading the whole server must not even load the code that could."""
    code = "import sys, bregma.server.app; print('bregma.update.cli' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "False"


def test_only_the_fetching_opens_a_mailbox_and_the_server_never_does():
    """Rule 11. Loading the whole server must not even load the code that could."""
    found = {str(p.relative_to(PACKAGE)) for p in PACKAGE.rglob("*.py") if "imaplib" in p.read_text()}
    assert found == {"jobs/mail/fetch/imap.py"}
    code = "import sys, bregma.server.app; print([m for m in sys.modules if m.startswith('bregma.jobs')])"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"


def test_only_a_command_sends_to_a_chat_and_the_server_never_does():
    """Rule 11. Loading the whole server must not even load the code that could. The form of a card is
    known to it, because tools hand one over, but not the sending."""
    names = "('bregma.summary', 'bregma.chat.send', 'bregma.secret')"
    code = f"import sys, bregma.server.app; print([m for m in sys.modules if m.startswith({names})])"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"

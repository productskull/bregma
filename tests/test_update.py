"""`bregma update` and the check in Settings. PyPI and uv are replaced by stand-ins."""

import io
import json
import subprocess
import urllib.error
from types import SimpleNamespace

import pytest

from bregma import __version__, cli, store, versions
from bregma.setup import plan as plans
from bregma.update import cli as update
from bregma.update import installed, pypi

NEXT = "999.0.0"


@pytest.fixture
def shelf(monkeypatch):
    """PyPI: what it answers, and what it was asked."""
    state = SimpleNamespace(answer=json.dumps({"info": {"version": NEXT}}).encode(), asked=[])

    def opened(request):
        state.asked.append(request)
        if isinstance(state.answer, Exception):
            raise state.answer
        return io.BytesIO(state.answer)

    monkeypatch.setattr(pypi, "_open", opened)
    return state


@pytest.fixture
def tool(tmp_path, monkeypatch):
    """Installed with `uv tool`. `now` is the version on disk after uv ran."""
    prefix = tmp_path / "tools" / "bregma"
    state = SimpleNamespace(
        how=installed.Installed(installed.TOOL, prefix, ("mail",)), now=NEXT, code=0, ran=[], env=None
    )

    def run(command, env=None, **options):
        state.ran.append(command[1:])
        if command[1:3] == ["tool", "upgrade"]:
            state.env = env
            return subprocess.CompletedProcess(command, state.code)
        if "-c" in command:
            return subprocess.CompletedProcess(command, 0, stdout=f"{state.now}\n")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(update.installed, "look", lambda: state.how)
    monkeypatch.setattr(update.subprocess, "run", run)
    monkeypatch.setattr(update.shutil, "which", lambda name: f"/bin/{name}")
    return state


@pytest.fixture
def shed(tmp_path, capsys):
    root = (tmp_path / "shed").resolve()
    assert cli.main(["setup", str(root), "--yes"]) == 0
    capsys.readouterr()
    return root


def says(monkeypatch, *given):
    left = iter(given)

    def reply(_):
        try:
            return next(left)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", reply)


def release(version):
    return json.dumps({"info": {"version": version}}).encode()


def renewed(root):
    return ["-I", "-m", "bregma", "setup", str(root), "--update"]


# What PyPI says --------------------------------------------------------------------------------


def test_versions_are_compared_as_numbers():
    assert versions.newer("0.14.0", "0.9.9") and not versions.newer("0.9.9", "0.14.0")
    assert not versions.newer("0.14.0", "0.14.0")
    for odd in ("1.0", "1.0.0rc1", "1.0.0\n", "v1.0.0", "", None, 3, "٣.0.0", "1.0.0; rm"):
        assert versions.parts(odd) is None and not versions.newer(odd, "0.0.1")


def test_the_request_is_one_fixed_address_and_says_nothing(shelf):
    assert pypi.newest() == NEXT
    [request] = shelf.asked
    assert request.full_url == "https://pypi.org/pypi/bregma/json"
    assert request.data is None and request.get_method() == "GET"
    assert dict(request.header_items()) == {"Accept": "application/json", "User-agent": "Bregma"}


@pytest.mark.parametrize(
    "answer",
    [
        b"",
        b"<html>",
        b"[]",
        b"{}",
        b'{"info": []}',
        b'{"info": {"version": 3}}',
        b"\xff\xfe",
        b"[" * 200_000,
        release("1.0.0<script>"),
        release("latest"),
        b" " * (pypi.MAX_BYTES + 1),
        TimeoutError("slow"),
        urllib.error.URLError("no network"),
        urllib.error.HTTPError(pypi.ADDRESS, 404, "", {}, io.BytesIO()),
        urllib.error.HTTPError(pypi.ADDRESS, 302, "", {}, io.BytesIO()),
        urllib.error.HTTPError(pypi.ADDRESS, 500, "", {}, io.BytesIO()),
    ],
    ids=lambda a: repr(a)[:20],
)
def test_a_broken_answer_is_one_plain_sentence(shelf, answer):
    shelf.answer = answer
    with pytest.raises(pypi.NoAnswer) as err:
        pypi.newest()
    assert str(err.value).endswith(".") and "\n" not in str(err.value)


def test_an_answer_that_never_ends_is_given_up(shelf, monkeypatch):
    clock = iter(range(0, 1000, 4))
    monkeypatch.setattr(pypi.time, "monotonic", lambda: next(clock))
    slow = SimpleNamespace(read1=lambda size: b" ")
    with pytest.raises(pypi.NoAnswer, match="too slow"):
        pypi._read(slow)


# How it was installed --------------------------------------------------------------------------


def test_each_kind_of_installation_is_recognised(tmp_path):
    source = tmp_path / "source"
    (source / "ui").mkdir(parents=True)
    (source / "ui/package.json").write_text("{}")
    prefix = tmp_path / "tools/bregma"
    prefix.mkdir(parents=True)
    package = prefix / "lib/bregma"
    assert installed.look(package, str(prefix)).kind == installed.OTHER
    receipt = prefix / installed.RECEIPT
    receipt.write_text('[tool]\nrequirements = [{ name = "bregma", extras = ["mail"], specifier = "==1" }]\n')
    how = installed.look(package, str(prefix))
    assert (how.kind, how.extras) == (installed.TOOL, ("mail",))
    assert how.command == 'uv tool install --upgrade "bregma[mail]"'
    for odd in ("not toml [", "[tool]\n", '[tool]\nrequirements = [{ name = "other" }]\n'):
        receipt.write_text(odd)
        assert installed.look(package, str(prefix)).command == "uv tool install --upgrade bregma"
    # a checkout installed as a tool still changes only through its source
    assert installed.look(source / "bregma", str(prefix)).kind == installed.CHECKOUT


@pytest.mark.parametrize("kind", [installed.CHECKOUT, installed.OTHER])
def test_what_uv_did_not_install_is_left_alone(shelf, tool, shed, capsys, kind):
    tool.how = installed.Installed(kind, tool.how.prefix)
    assert cli.main(["update", str(shed)]) == 1
    assert "Update it" in capsys.readouterr().err
    assert tool.ran == [] and shelf.asked == []


# The command -----------------------------------------------------------------------------------


@pytest.mark.parametrize("version, code", [(NEXT, 10), (__version__, 0), ("0.0.1", 0)])
def test_check_only_looks(shelf, tool, shed, version, code):
    shelf.answer = release(version)
    assert cli.main(["update", "--check"]) == code
    assert tool.ran == []


def test_check_without_a_network_is_an_error(shelf, tool, capsys):
    shelf.answer = urllib.error.URLError("no network")
    assert cli.main(["update", "--check"]) == 1
    assert capsys.readouterr().err == "bregma: PyPI could not be reached.\n"


def test_a_newer_version_is_installed_and_the_new_one_renews_the_workspace(
    shelf, tool, shed, monkeypatch, capsys
):
    says(monkeypatch, "y")
    assert cli.main(["update", str(shed)]) == 0
    assert tool.ran[0] == ["tool", "upgrade", "bregma"]
    assert tool.env["UV_TOOL_DIR"] == str(tool.how.prefix.parent)
    assert tool.ran[-1] == renewed(shed)
    out = capsys.readouterr().out
    assert f"{NEXT} is out" in out and pypi.NOTES in out and "run bregma open again" in out


@pytest.mark.parametrize("given", [["n"], [""], []])
def test_without_a_yes_nothing_is_installed(shelf, tool, shed, monkeypatch, given):
    says(monkeypatch, *given)
    assert cli.main(["update", str(shed)]) == (0 if given else 1)
    assert tool.ran == []


def test_the_newest_version_still_renews_the_workspace(shelf, tool, shed, capsys):
    shelf.answer = release(__version__)
    assert cli.main(["update", str(shed)]) == 0
    assert tool.ran == [renewed(shed)]
    assert "up to date" in capsys.readouterr().out


def test_without_a_network_the_workspace_part_is_still_offered(shelf, tool, shed, capsys):
    shelf.answer = urllib.error.URLError("no network")
    assert cli.main(["update", str(shed)]) == 1
    assert tool.ran == [renewed(shed)]
    assert "could not be reached" in capsys.readouterr().err


def test_an_upgrade_that_changes_nothing_says_so_and_how(shelf, tool, shed, monkeypatch, capsys):
    says(monkeypatch, "y")
    tool.now = __version__
    assert cli.main(["update", str(shed)]) == 1
    said = capsys.readouterr()
    assert 'uv tool install --upgrade "bregma[mail]"' in said.err and "is now" not in said.out


def test_a_failed_upgrade_and_a_missing_uv_are_told(shelf, tool, shed, monkeypatch, capsys):
    says(monkeypatch, "y", "y")
    tool.code = 2
    assert cli.main(["update", str(shed)]) == 1
    assert "could not install" in capsys.readouterr().err
    monkeypatch.setattr(update.shutil, "which", lambda name: None)
    assert cli.main(["update", str(shed)]) == 1
    assert "uv was not found" in capsys.readouterr().err


def test_a_folder_setup_did_not_make_is_not_touched(shelf, tool, garden, capsys):
    shelf.answer = release(__version__)
    assert cli.main(["update", str(garden)]) == 0
    assert tool.ran == [] and list(garden.iterdir()) == [garden / "tasks"]
    assert cli.main(["update", str(garden / "nowhere")]) == 2


def test_the_last_workspace_is_used_when_none_is_named(shelf, tool, shed, tmp_path, monkeypatch):
    shelf.answer = release(__version__)
    monkeypatch.chdir(tmp_path)
    store.remember(shed)
    assert cli.main(["update"]) == 0
    assert tool.ran == [renewed(shed)]


# The page and the server -----------------------------------------------------------------------


def ask(client, body=None, **headers):
    sent = {"X-Bregma-Token": client.token, **headers}
    return client.post("/api/v1/update/check", json=body or {}, headers=sent)


def test_the_check_needs_the_sign_in_and_the_token(client, app, shelf):
    assert ask(client, **{"X-Bregma-Token": "wrong"}).status_code == 403
    assert client.get("/api/v1/update/check").status_code == 405
    assert ask(client, {"address": "https://example.org"}).status_code == 422
    client.cookies.clear()
    assert ask(client).status_code == 401
    assert client.get("/api/v1/setup").status_code == 401
    assert shelf.asked == []


def test_the_check_answers_and_changes_nothing(client, app, garden, shelf, monkeypatch):
    synced = []
    monkeypatch.setattr(app.state.sync, "touch", lambda: synced.append(1))
    answer = ask(client)
    assert answer.status_code == 200
    assert answer.json() == {
        "newest": NEXT, "newer": True, "notes": pypi.NOTES, "installed": installed.look().kind,
    }  # fmt: skip
    shelf.answer = release("0.0.1")
    assert ask(client).json()["newer"] is False
    shelf.answer = b"<script>"
    failed = ask(client)
    assert failed.status_code == 502 and failed.json()["error"]["code"] == "no_answer"
    assert synced == [] and [p.name for p in garden.iterdir()] == ["tasks"]


def test_nothing_is_asked_by_itself(client, shelf, shed, monkeypatch):
    """Rule 11: not at the start, not by a page, not by setup."""
    for path in ("/", "/settings", "/api/v1/bootstrap", "/api/v1/setup", "/api/v1/status"):
        assert client.get(path).status_code == 200
    assert cli.main(["setup", str(shed), "--update"]) == 0
    assert plans.behind(shed) is False
    assert shelf.asked == []


def test_the_start_says_when_the_workspace_is_behind(shed, monkeypatch, capsys):
    monkeypatch.setattr(cli.launch, "running", lambda state: {"port": 8800, "server": "x"})
    monkeypatch.setattr(cli.launch, "link", lambda state, live: "http://address")
    assert cli.main(["open", str(shed), "--no-browser"]) == 0
    assert capsys.readouterr().out == "http://address\n"
    monkeypatch.setattr(cli.plans, "behind", lambda root: True)
    assert cli.main(["open", str(shed), "--no-browser"]) == 0
    assert f"bregma setup {shed} --update\n" in capsys.readouterr().out


def test_the_page_knows_when_the_workspace_is_behind(client, garden, monkeypatch):
    answer = client.get("/api/v1/setup").json()
    assert answer == {"behind": False, "command": f"bregma setup {garden} --update"}
    monkeypatch.setattr(plans, "behind", lambda root: True)
    assert client.get("/api/v1/setup").json()["behind"] is True

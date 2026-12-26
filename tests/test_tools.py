"""docs/TOOLS.md: reading, allowing and running the tools of a workspace. Real processes."""

import io
import json
import os
import stat
import sys
import time

import pytest

from bregma import cli, store
from bregma.tools import NotAllowed, ToolError, describe, run

CARD = {"title": "Frogs", "numbers": [["In the pond", "4"]]}
SAYS_CARD = f"print('''{json.dumps(CARD)}''')"
ECHO = """import json, os, sys
told = json.load(sys.stdin)
print(json.dumps({"title": json.dumps([told, sorted(os.environ), os.getcwd()])}))
"""


@pytest.fixture
def make(garden):
    def tool(code=SAYS_CARD, at="frogs", **more):
        folder = garden / "tools" / at
        folder.mkdir(parents=True, exist_ok=True)
        about = {"schema": 1, "name": "Frogs", "about": "Counts frogs.", "run": ["python3", "run.py"], **more}
        (folder / "tool.json").write_text(json.dumps({k: v for k, v in about.items() if v is not None}))
        (folder / "run.py").write_text(code)
        return describe.get(garden, at)

    return tool


def allowed(garden, tool):
    run.allow(garden, tool, describe.mark(tool))
    return tool


def tool_cli(garden, *words):
    return cli.main(["tool", *words, "--folder", str(garden)])


@pytest.mark.parametrize(
    "more",
    [
        {"schema": 2}, {"name": ""}, {"about": None}, {"run": "python3 run.py"}, {"run": [1]},
        {"rnu": []},
        {"seconds": 0}, {"seconds": True}, {"home": "yes"}, {"inputs": {}},
        {"inputs": [{"id": "Days", "label": "Days"}]},
        {"inputs": [{"id": "a", "label": "A", "type": "file"}]},
        {"inputs": [{"id": "a", "label": "A", "type": "choice"}]},
        {"inputs": [{"id": "a", "label": "A", "type": "number", "default": "x"}]},
        {"inputs": [{"id": "a", "label": "A"}] * 2}, {"run": [], "inputs": [{"id": "a", "label": "A"}]},
    ],
)  # fmt: skip
def test_a_wrong_description_is_named_and_the_others_go_on(garden, make, more):
    make(at="newts")
    assert make(**more).problem
    assert [t.problem == "" for t in describe.every(garden)] == [False, True]


def test_folders_that_are_no_tools_are_not_listed(garden, make, tmp_path):
    make()
    (garden / "tools/notes").mkdir()
    (garden / "tools/linked").symlink_to(garden / "tools/frogs")
    assert [t.id for t in describe.every(garden)] == ["frogs"]
    for name in ("../tasks", "linked", "", "nothing"):
        with pytest.raises(ToolError):
            describe.get(garden, name)


def test_it_gets_its_inputs_as_data_and_no_stray_keys(garden, make, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "secret")
    inputs = [
        {"id": "who", "label": "Who"},
        {"id": "days", "label": "Days", "type": "number", "default": "7"},
    ]
    tool = allowed(garden, make(ECHO, inputs=inputs))
    words = '$(touch x); "é'
    told, env, where = json.loads(run.start(garden, tool, {"who": words})["title"])
    assert told["inputs"] == {"who": words, "days": 7}
    assert "SOME_API_KEY" not in env and {"BREGMA_WORKSPACE", "BREGMA_TOOL_DATA"} <= set(env)
    assert os.path.realpath(where) == str(tool.folder)


def test_wrong_inputs_are_refused(garden, make):
    inputs = [
        {"id": "days", "label": "Days", "type": "number", "needed": True},
        {"id": "day", "label": "Day", "type": "date"},
        {"id": "pond", "label": "Pond", "type": "choice", "choices": ["big", "small"]},
    ]
    tool = make(inputs=inputs)
    good = {"days": "2.5", "day": "2030-03-10", "pond": "big"}
    assert describe.values(tool, good) == {"days": 2.5, "day": "2030-03-10", "pond": "big"}
    for wrong in ({"days": ""}, {"days": "nan"}, {"day": "10.03."}, {"pond": "sea"}, {"x": "1"}, {"days": 2}):
        with pytest.raises(ToolError):
            describe.values(tool, good | wrong)


def test_it_runs_only_after_a_yes_and_asks_again_when_a_file_changed(garden, make):
    tool = make()
    assert run.state(garden, tool) == "new"
    with pytest.raises(NotAllowed):
        run.start(garden, tool, {})
    allowed(garden, tool)
    assert run.start(garden, tool, {}) == CARD
    (tool.folder / "data/kept.txt").write_text("its own data")
    assert run.state(garden, tool) == "ready"
    (tool.folder / "helper.py").write_text("")
    assert run.state(garden, tool) == "changed"
    with pytest.raises(NotAllowed):
        run.start(garden, tool, {})


def test_a_yes_counts_only_for_what_was_seen_and_stays_on_this_computer(garden, make, state_home):
    tool = make()
    seen = describe.mark(tool)
    (tool.folder / "run.py").write_text("print('else')")
    with pytest.raises(NotAllowed):
        run.allow(garden, tool, seen)
    allowed(garden, tool)
    [kept] = state_home.rglob("tools.json")
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600 and not list(garden.rglob("tools.json"))


def test_a_link_in_a_tool_is_refused(garden, make):
    tool = make()
    (tool.folder / "more.py").symlink_to("/etc/hosts")
    with pytest.raises(ToolError):
        describe.mark(tool)
    assert run.about(garden, tool)["state"] == "broken"


@pytest.mark.parametrize(
    ("code", "says"),
    [
        ("import sys; sys.exit('The pond is dry.')", "The pond is dry."),
        ("print('hello')", "That is no card"),
        ('print(\'{"title": "a", "colour": "red"}\')', "does not take"),
        ("print('x' * 2_000_000)", "too"),
    ],
)
def test_what_went_wrong_is_said(garden, make, code, says):
    with pytest.raises(ToolError, match=says):
        run.start(garden, allowed(garden, make(code)), {})


def test_one_that_does_not_end_is_ended_with_what_it_started(garden, make):
    code = """import subprocess, time
p = subprocess.Popen(['sleep', '30'])
open('data/pid', 'w').write(str(p.pid))
time.sleep(30)"""
    tool = allowed(garden, make(code, seconds=1))
    began = time.monotonic()
    with pytest.raises(ToolError, match="longer than 1 second"):
        run.start(garden, tool, {})
    assert time.monotonic() - began < 5
    time.sleep(0.1)
    with pytest.raises(ProcessLookupError):
        os.kill(int((tool.folder / "data/pid").read_text()), 0)


def test_a_program_that_is_not_there_is_said(garden, make):
    with pytest.raises(ToolError, match="could not be started"):
        run.start(garden, allowed(garden, make(run=["no-such-program"])), {})


def test_a_failure_keeps_the_last_good_card(garden, make, capsys):
    allowed(garden, make())
    assert tool_cli(garden, "run", "frogs") == 0
    allowed(garden, make("import sys; sys.exit('Dry.')"))
    assert tool_cli(garden, "run", "frogs") == 1
    last = run.last(garden, describe.get(garden, "frogs"))
    assert (last["ok"], last["card"]) == (False, CARD) and "Dry." in last["why"]
    (garden / ".bregma/tool-frogs.json").write_text("{")
    assert run.last(garden, describe.get(garden, "frogs")) is None


def test_try_needs_no_yes_and_keeps_nothing(garden, make, capsys):
    make()
    assert tool_cli(garden, "try", "frogs") == 0
    assert "In the pond: 4" in capsys.readouterr().out
    assert not (garden / ".bregma").exists()
    assert tool_cli(garden, "run", "frogs") == 5


def test_a_skill_fills_a_card_without_a_script(garden, make, monkeypatch, capsys):
    make(run=None)
    said = io.TextIOWrapper(io.BytesIO(json.dumps(CARD).encode()))
    monkeypatch.setattr(sys, "stdin", said)
    assert tool_cli(garden, "show", "frogs") == 0
    about = run.about(garden, describe.get(garden, "frogs"))
    assert about["state"] == "skill" and about["last"]["card"] == CARD


def test_a_new_tool_works_from_the_start(garden, tmp_path, capsys):
    (tmp_path / "other/tasks").mkdir(parents=True)
    store.remember(tmp_path / "other")  # opened last, and still not the one the tool works with
    (garden / "tools").mkdir()
    (garden / ".bregma").mkdir()
    assert cli.main(["task", "add", "Rake", "--priority", "critical", "--folder", str(garden)]) == 0
    words = ("--name", 'The "week"', "--about", "What is on\nthis week.")
    assert tool_cli(garden, "new", "week", *words) == 0
    capsys.readouterr()
    assert tool_cli(garden, "try", "week", "most=1") == 0
    assert "Rake" in capsys.readouterr().out
    assert tool_cli(garden, "try", "week", "most=0") == 1
    assert "At most must be 1 or more." in capsys.readouterr().err
    assert tool_cli(garden, "new", "week", *words) == 1
    assert tool_cli(garden, "new", "../week", *words) == 1


# In the browser --------------------------------------------------------------------------------


def post(client, path, body, **headers):
    return client.post(
        f"/api/v1/tools/{path}", json=body, headers={"X-Bregma-Token": client.token, **headers}
    )


def test_from_the_yes_to_the_card(garden, make, client):
    make(home=True)
    [shown] = client.get("/api/v1/tools").json()["tools"]
    assert (shown["state"], shown["files"]) == ("new", ["run.py", "tool.json"])
    assert post(client, "frogs/run", {"inputs": {}}).status_code == 409
    assert post(client, "frogs/allow", {"mark": "0" * 64}).json()["error"]["code"] == "changed"
    [ready] = post(client, "frogs/allow", {"mark": shown["mark"]}).json()["tools"]
    assert (ready["state"], ready["files"], ready["last"]) == ("ready", [], None)
    [done] = post(client, "frogs/run", {"inputs": {}}).json()["tools"]
    assert done["last"]["ok"] and done["last"]["card"] == CARD


def test_what_the_server_refuses(garden, make, client, anon):
    allowed(garden, make())
    assert post(client, "nothing/run", {"inputs": {}}).status_code == 404
    assert post(client, "..%2Ffrogs/run", {"inputs": {}}).status_code == 404
    assert post(client, "frogs/run", {"inputs": {"x": "1"}}).status_code == 409
    assert post(client, "frogs/run", {"inputs": {}, "unchecked": True}).status_code == 422
    assert post(client, "frogs/run", {"inputs": {}}, **{"X-Bregma-Token": "no"}).status_code == 403
    assert not (garden / ".bregma/tool-frogs.json").exists()
    anon.cookies.clear()
    assert anon.get("/api/v1/tools").status_code == 401


def test_without_tools_there_is_nothing(client):
    assert client.get("/api/v1/tools").json() == {"exists": False, "tools": []}

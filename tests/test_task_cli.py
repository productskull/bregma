"""`bregma task` and `bregma sync`: what agents and scripts use."""

import json
import os
import subprocess

import pytest
from conftest import write_settings
from task_helpers import make, put

from bregma import cli, store
from bregma.tasks import kept, terminal

NOTE = 'a "b"\n$c\n'


@pytest.fixture
def run(garden, capsys, monkeypatch):
    write_settings(garden, {})
    monkeypatch.chdir(garden)

    def go(*args, stdin=None):
        if stdin is not None:
            import io

            monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
        code = cli.main(["task", *args])
        out = capsys.readouterr()
        return code, out.out, out.err

    return go


@pytest.fixture
def ask(run):
    """The answer as JSON."""

    def go(*args, **how):
        code, out, _ = run(*args, "--json", **how)
        return code, json.loads(out)

    return go


def text(garden, name, folder="tasks"):
    return (garden / folder / name).read_text()


def test_list_filters_like_the_page(garden, ask, run):
    make(garden, "rake.md", title="Rake", priority="critical", project="beds")
    make(garden, "new.md", title="New", priority="untriaged")
    make(garden, "wait.md", title="Wait", status="waiting", waiting_on="Robin")
    make(garden, "late.md", title="Late", due="2020-01-01")
    make(garden, "far.md", title="Far", due="2999-01-01", assignee="Robin, Kim")

    def found(*args):
        return [t["name"] for t in ask("list", *args)[1]["tasks"]]

    assert found() == ["late.md", "far.md", "rake.md", "wait.md"]
    assert found("--focus", "triage") == ["new.md"]
    assert found("--focus", "today") == ["late.md", "rake.md"]
    assert found("--focus", "waiting") == ["wait.md"]
    assert found("--priority", "prioritized") == ["late.md"]
    assert found("--project", "Beds") == ["rake.md"]
    assert found("--project", "") == ["late.md", "far.md", "wait.md"]
    assert found("--person", "kim") == ["far.md"]
    assert found("--due", "later", "--due", "overdue") == ["late.md", "far.md"]
    assert run("list", "--count")[1] == "4\n"
    assert "late.md@" in run("list")[1]


def test_find_looks_into_notes_and_the_archive(garden, run, ask):
    put(garden, "a.md", "---\ntitle: Hose\n---\nBuy at the Market\nblue\n")
    put(garden, "b.md", "---\ntitle: Old hose\nstatus: done\n---\nmarket\n", "tasks/archive")
    assert [t["name"] for t in ask("find", "hose", "MARKET")[1]["tasks"]] == ["a.md"]
    both = ask("find", "hose", "market", "--archive")[1]["tasks"]
    assert [(t["name"], t["archived"]) for t in both] == [("a.md", False), ("b.md", True)]
    assert both[0]["lines"] == [{"line": 1, "text": "Buy at the Market"}]
    assert run("find", "nowhere")[1] == "Nothing found.\n"


def test_add_is_untriaged_and_names_similar_ones(garden, ask, run):
    make(garden, "order-tulip-bulbs.md", title="Order tulip bulbs")
    code, out = ask(
        "add", "Order more tulip bulbs", "--due", "2030-04-01", "--note", "-", stdin='a "b"\n$c\n'
    )
    assert code == 0 and out["task"]["priority"] == "untriaged"
    assert [t["name"] for t in out["similar"]] == ["order-tulip-bulbs.md"]
    assert text(garden, "order-more-tulip-bulbs.md").endswith('---\na "b"\n$c\n')
    assert ask("add", "Seeds", "--priority", "backlog")[1]["task"]["priority"] == "backlog"
    assert ask("add", "Fixed", "--name", "books-2030-03")[1]["task"]["name"] == "books-2030-03.md"
    assert run("add", "Again", "--name", "books-2030-03")[0] == terminal.CHANGED
    assert run("add", "Nothing", "--dry-run")[1] == "would add: Nothing\n"
    assert not (garden / "tasks" / "nothing.md").exists()
    assert run("add", "Bad", "--due", "tomorrow")[0] == 1


def test_set_several_with_versions_and_a_dry_run(garden, ask, run):
    a, b = make(garden, "a.md", title="A"), make(garden, "b.md", title="B")
    before = a.read_bytes(), b.read_bytes()
    code, out = ask("set", "a", "b.md", "project=beds", "due=2030-05-01", "--dry-run")
    assert code == 0 and all(r["dry_run"] and len(r["changes"]) == 2 for r in out["results"])
    assert (a.read_bytes(), b.read_bytes()) == before

    versions = [t["version"][:12] for t in ask("show", "a", "b")[1]["results"] for t in [t["task"]]]
    b.write_text(b.read_text() + "changed meanwhile\n")
    code, out = ask("set", f"a@{versions[0]}", f"b@{versions[1]}", "project=beds")
    assert code == terminal.CHANGED
    assert [r["ok"] for r in out["results"]] == [True, False]
    assert "changed meanwhile" in out["results"][1]["task"]["note"]
    assert "project: beds" in text(garden, "a.md") and "project" not in text(garden, "b.md")

    code, out = ask("set", "a", "project=")
    assert out["results"][0]["task"]["project"] == ""
    assert ask("set", "a", "project=")[1]["results"][0]["undo"] is None
    assert run("set", "a", "size=3")[0] == 2 and run("set", "a")[0] == 2
    assert run("set", "a", "b", "title=Same")[0] == 2
    assert run("set", "gone", "project=x")[0] == 1


def test_done_drop_reopen_and_undo(garden, ask, run):
    path = make(garden, "a.md", title="A", status="waiting")
    make(garden, "b.md", title="B")
    before = path.read_bytes()
    code, out = ask("done", "a", "b", "gone")
    assert code == 1 and [r["ok"] for r in out["results"]] == [True, True, False]
    assert not path.exists() and "status: done" in text(garden, "a.md", "tasks/archive")
    assert run("undo", out["results"][0]["undo"])[0] == 0
    assert path.read_bytes() == before
    assert run("undo", out["results"][0]["undo"])[0] == 1  # once
    code, _, err = run("reopen", "a", "b")
    assert code == 1 and "open already" in err and (garden / "tasks" / "b.md").exists()
    assert "status: waiting" in path.read_text()
    run("drop", "a", "--why", "Too late")
    assert text(garden, "a.md", "tasks/archive").rstrip().endswith(": dropped. Too late")


def test_undo_leaves_a_file_that_changed_and_takes_no_odd_ids(garden, ask, run):
    path = make(garden, "a.md", title="A")
    key = ask("set", "a", "project=beds")[1]["results"][0]["undo"]
    path.write_text(path.read_text() + "later\n")
    assert run("undo", key)[0] == 1 and "later" in path.read_text()
    for odd in ("../../x", "", "zzzzzzzz"):
        assert run("undo", odd)[0] == 1
    folder = store.state_dir(garden) / "undo"
    assert [p.stat().st_mode & 0o777 for p in folder.iterdir()] == [0o600]


def test_old_undos_are_thrown_away(garden, ask):
    make(garden, "a.md", title="A")
    ask("set", "a", "project=one")
    old = next((store.state_dir(garden) / "undo").iterdir())
    os.utime(old, (1, 1))
    ask("set", "a", "project=two")
    assert not old.exists()
    assert kept.DAYS == 7


def test_edit_replaces_one_exact_passage(garden, run):
    path = put(garden, "a.md", "---\r\ntitle: A\r\n---\r\none two\r\ntwo\r\nthree\r\n")
    assert run("edit", "a", "--old", "two", "--new", "x")[0] == 1
    assert run("edit", "a", "--old", "four", "--new", "x")[0] == 1
    assert run("edit", "a", "--old", "two\nthree", "--new", "-", stdin="2\n3")[0] == 0
    assert path.read_bytes() == b"---\r\ntitle: A\r\n---\r\none two\r\n2\r\n3\r\n"


def test_a_note_gets_the_day_and_an_empty_line_before(garden, run):
    path = make(garden, "a.md", title="A")
    assert run("note", "a", "Called them")[0] == 0
    lines = path.read_text().splitlines()
    assert lines[-3:-1] == ["Water the beds.", ""] and lines[-1].endswith(": Called them")
    assert run("note", "a", " ")[0] == 1


def test_check_ticks_the_one_that_fits(garden, run):
    path = put(garden, "a.md", "---\ntitle: A\n---\n- [ ] buy\n- [ ] buy more\n- [ ] dig\n")
    assert run("check", "a", "buy")[0] == 0  # the exact one, though another holds the word
    assert run("check", "a", "di")[0] == 0
    assert path.read_text().endswith("- [x] buy\n- [ ] buy more\n- [x] dig\n")
    assert run("check", "a", "DIG", "--off")[0] == 0
    assert run("check", "a", "u")[0] == 1 and run("check", "a", "rake")[0] == 1
    assert path.read_text().endswith("- [x] buy\n- [ ] buy more\n- [ ] dig\n")


def test_merge_keeps_both_notes_and_undo_takes_both_back(garden, ask, run):
    a, b = make(garden, "a.md", title="Hose"), make(garden, "b.md", title="Buy hose", other="keep")
    before = a.read_bytes(), b.read_bytes()
    code, out = ask("merge", "a", "--into", "b")
    assert code == 0 and not a.exists()
    assert "merged from Hose (a.md)" in b.read_text() and b.read_text().count("Water the beds.") == 2
    gone = text(garden, "a.md", "tasks/archive")
    assert "status: dropped" in gone and "merged into b.md" in gone
    assert run("undo", out["undo"])[0] == 0
    assert (a.read_bytes(), b.read_bytes()) == before
    assert run("merge", "a", "--into", "a")[0] == 1
    run("done", "a")
    assert run("merge", "b", "--into", "a")[0] == 1


def test_merge_undo_is_all_or_nothing(garden, ask, run):
    a, b = make(garden, "a.md", title="A"), make(garden, "b.md", title="B")
    key = ask("merge", "a", "--into", "b")[1]["undo"]
    b.write_text(b.read_text() + "more\n")
    assert run("undo", key)[0] == 1
    assert not a.exists() and (garden / "tasks" / "archive" / "a.md").exists()


def git(root, *args):
    who = ["-c", "user.name=Robin", "-c", "user.email=robin@example.org", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *who, *args], cwd=root, check=True, capture_output=True)


def test_history_follows_a_task_into_the_archive(garden, ask, run):
    assert run("history", "a")[0] == 1
    path = make(garden, "a.md", title="A", status="open", due="2030-01-01")
    make(garden, "a.md", folder="tasks/archive", title="An older one", status="done")
    assert "no git history" in run("history", "a")[2]
    git(garden, "init", "-q")
    git(garden, "add", ".")
    git(garden, "commit", "-qm", "one")
    path.write_text(path.read_text().replace("2030-01-01", "2030-02-02") + "Rain\n")
    git(garden, "commit", "-qam", "two")
    ask("done", "a")
    steps = ask("history", "a-2")[1]["steps"]
    assert [s["what"] for s in steps] == ["moved", "changed", "added"]
    git(garden, "add", ".")
    git(garden, "commit", "-qm", "three")
    steps = ask("history", "a-2")[1]["steps"]
    assert [s["what"] for s in steps] == ["moved", "changed", "added"]
    assert steps[1]["fields"] == [{"field": "due", "old": "2030-01-01", "new": "2030-02-02"}]
    assert steps[1]["note"] == ["+Rain"] and steps[1]["who"] == "Robin"
    assert "status: open -> done" in run("history", "a-2")[1]


def test_a_name_never_leads_outside(garden, run):
    (garden / "secret.md").write_text("---\ntitle: x\n---\n")
    for name in ("../secret", "/etc/hosts", ".hidden"):
        assert run("show", name)[0] == 1
        assert run("set", name, "project=x")[0] == 1


def test_the_workspace_around_the_folder_comes_first(garden, tmp_path, monkeypatch, run, capsys):
    other = tmp_path / "other"
    (other / "tasks").mkdir(parents=True)
    store.remember(other)
    (garden / "deep").mkdir()
    monkeypatch.chdir(garden / "deep")
    assert terminal.folder(None) == garden
    monkeypatch.chdir(tmp_path)
    assert terminal.folder(None) == other.resolve()
    assert run("list", "--folder", str(tmp_path / "gone"))[0] == 2


def test_link_needs_a_running_server(garden, run):
    make(garden, "a.md", title="A")
    code, _, err = run("link", "a")
    assert code == 1 and "bregma open" in err


def test_sync_says_what_is_wrong(garden, capsys):
    write_settings(garden, {})
    assert cli.main(["sync", str(garden)]) == 1
    assert "off" in capsys.readouterr().err
    write_settings(garden, {"sync": {"git": True}})
    assert cli.main(["sync", str(garden), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["problem"]["code"] == "setup"


def test_sync_sends_and_names_open_questions(garden, capsys, monkeypatch):
    write_settings(garden, {"sync": {"git": True}})
    monkeypatch.setattr("bregma.sync.cli.sync", lambda root: [])
    assert cli.main(["sync", str(garden)]) == 0
    question = {"name": "a.md", "title": "A", "field": "due", "here": "x", "there": "y"}
    monkeypatch.setattr("bregma.sync.cli.sync", lambda root: [question])
    capsys.readouterr()
    assert cli.main(["sync", str(garden)]) == 3
    assert "a.md" in capsys.readouterr().out

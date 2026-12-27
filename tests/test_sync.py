"""Section 9 of TASKS.md with real repositories: what two copies end up with."""

import datetime as dt
import json

import pytest
from sync_helpers import SETTINGS, commit, git, pair, rake, send, text, write

from bregma.now import log, windows
from bregma.sync import git as runner
from bregma.sync.git import SyncProblem
from bregma.sync.run import Copy, sync

FILES = {
    "tasks/rake.md": rake(),
    "tasks/dig.md": text(title="Dig", status="open", note="one\ntwo\nthree\nfour\nfive\n"),
    "tasks/README.md": "How tasks work\n",
    "tasks/archive/old.md": text(title="Old", status="done", completed="2030-01-01"),
    "notes/beds.md": "beds\n",
    "notes/soil.md": "soil\n",
    ".bregma/workspace.json": SETTINGS,
}


@pytest.fixture(autouse=True)
def person(monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Robin")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "robin@example.org")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def copies(tmp_path):
    return pair(tmp_path, FILES)


def in_step(here, there):
    """Both copies hold the same commit, and `here` has nothing left over."""
    git(there, "pull", "-q", "--rebase")
    assert git(here, "rev-parse", "HEAD^{tree}") == git(there, "rev-parse", "HEAD^{tree}")
    assert git(here, "status", "--porcelain") == ""


def read(root, path):
    return (root / path).read_text()


def test_a_change_goes_out_and_one_comes_in(copies):
    here, there = copies
    write(here, "tasks/rake.md", rake(priority="critical"))
    write(here, "tasks/new.md", text(title="New"))
    write(there, "tasks/dig.md", text(title="Dig deeper"))
    send(there)
    assert sync(here) == []
    assert "Dig deeper" in read(here, "tasks/dig.md")
    in_step(here, there)
    assert "critical" in read(there, "tasks/rake.md") and (there / "tasks/new.md").exists()


def test_what_came_in_is_in_the_list_of_changes(copies):
    here, there = copies
    write(here, "tasks/rake.md", rake(priority="critical"))  # its own change is not
    write(there, "tasks/dig.md", text(title="Dig deeper", status="open", note="one\ntwo\n"))
    write(there, "tasks/new.md", text(title="New"))
    write(there, "notes/beds.md", "more beds\n")
    send(there)
    assert sync(here) == []
    found = log.read(here, windows.now() - dt.timedelta(hours=1))
    assert [(c["by"], c["what"], c["name"]) for c in found] == [
        ("sync", "changed", "dig.md"),
        ("sync", "added", "new.md"),
    ]
    assert found[0]["fields"] == [{"field": "title", "old": "Dig", "new": "Dig deeper"}]


def test_nothing_to_do_makes_no_commit(copies):
    here, _ = copies
    before = git(here, "rev-parse", "HEAD")
    assert sync(here) == [] and git(here, "rev-parse", "HEAD") == before


def test_other_work_in_the_folder_is_left_as_it_is(copies):
    here, there = copies
    write(here, "tasks/rake.md", rake(priority="critical"))
    write(here, "notes/beds.md", "half a sentence")
    write(here, "notes/soil.md", "staged\n")
    git(here, "add", "notes/soil.md")
    write(here, "notes/soil.md", "staged, then more\n")
    write(here, "notes/untracked.md", "x")
    write(there, "tasks/dig.md", text(title="Dig deeper"))
    send(there)
    assert sync(here) == []
    assert git(here, "status", "--porcelain").split("\n") == [
        "M notes/beds.md",
        "MM notes/soil.md",
        "?? notes/untracked.md",
    ]
    assert git(here, "show", ":notes/soil.md") == "staged"
    git(there, "pull", "-q")
    assert read(there, "notes/beds.md") == "beds\n" and "critical" in read(there, "tasks/rake.md")


def test_a_moved_a_removed_and_an_already_staged_file_are_sent(copies):
    here, there = copies
    (here / "tasks/rake.md").rename(here / "tasks/archive/rake.md")
    git(here, "rm", "-q", "tasks/dig.md")
    write(here, "tasks/plant tulips ä.md", text(title="Tulips"))
    git(here, "add", "-A", "tasks/plant tulips ä.md")
    assert sync(here) == []
    in_step(here, there)
    assert (there / "tasks/archive/rake.md").exists() and not (there / "tasks/dig.md").exists()
    assert (there / "tasks/plant tulips ä.md").exists()


def test_leftover_temporary_files_are_not_sent(copies):
    here, there = copies
    write(here, "tasks/.rake.md.0a1b2c.tmp", "half")
    assert sync(here) == []
    assert git(here, "log", "--oneline").count("\n") == 0


def test_different_fields_of_one_task_both_stay(copies):
    here, there = copies
    write(here, "tasks/rake.md", rake(priority="critical"))
    write(there, "tasks/rake.md", rake(due="2030-04-01").replace("---\nWater", "assignee: robin\n---\nWater"))
    send(there)
    assert sync(here) == []
    assert read(here, "tasks/rake.md") == rake(priority="critical", due="2030-04-01").replace(
        "---\nWater", "assignee: robin\n---\nWater"
    )
    in_step(here, there)


@pytest.mark.parametrize("finisher", ["here", "there"])
def test_finished_on_one_side_and_changed_on_the_other(copies, finisher):
    here, there = copies
    done, other = (here, there) if finisher == "here" else (there, here)
    (done / "tasks/rake.md").unlink()
    write(done, "tasks/archive/rake.md", rake(status="done", completed="2030-03-10"))
    write(other, "tasks/rake.md", rake(project="lawn"))
    send(there)
    assert sync(here) == []
    assert not (here / "tasks/rake.md").exists()
    assert read(here, "tasks/archive/rake.md") == rake(status="done", project="lawn", completed="2030-03-10")
    in_step(here, there)


def test_finished_on_both_sides_takes_the_earlier_day(copies):
    here, there = copies
    for root, day in ((here, "2030-03-11"), (there, "2030-03-10")):
        (root / "tasks/rake.md").unlink()
        write(root, "tasks/archive/rake.md", rake(status="done", completed=day))
    send(there)
    assert sync(here) == []
    assert "completed: 2030-03-10" in read(here, "tasks/archive/rake.md")
    in_step(here, there)


def test_the_same_field_is_a_question_and_nothing_moves_until_it_is_answered(copies):
    here, there = copies
    write(here, "tasks/rake.md", rake(due="2030-04-01"))
    write(here, "tasks/new.md", text(title="New"))
    write(there, "tasks/rake.md", rake(due="2030-05-01", priority="critical"))
    send(there)
    remote = git(there, "rev-parse", "HEAD")
    [question] = sync(here)
    assert {k: v for k, v in question.items() if k != "id"} == {
        "name": "rake.md", "title": "Rake", "field": "due",
        "here": "2030-04-01", "there": "2030-05-01", "both": False,
    }  # fmt: skip
    assert read(here, "tasks/rake.md") == rake(due="2030-04-01")
    git(there, "fetch", "-q")
    assert git(there, "rev-parse", "origin/main") == remote

    # an answer to another value does not count
    write(there, "tasks/rake.md", rake(due="2030-06-01", priority="critical"))
    send(there)
    [again] = sync(here, {question["id"]: "there"}.get)
    assert again["id"] != question["id"] and again["there"] == "2030-06-01"

    assert sync(here, {again["id"]: "there"}.get) == []
    assert read(here, "tasks/rake.md") == rake(due="2030-06-01", priority="critical")
    in_step(here, there)


@pytest.mark.parametrize("take", ["here", "there"])
def test_the_status_decides_the_folder_and_the_day(copies, take):
    here, there = copies
    write(here, "tasks/rake.md", rake(status="waiting"))
    (there / "tasks/rake.md").unlink()
    write(there, "tasks/archive/rake.md", rake(status="done", completed="2030-03-10"))
    send(there)
    [question] = sync(here)
    assert question["field"] == "status"
    assert sync(here, {question["id"]: take}.get) == []
    if take == "here":
        assert not (here / "tasks/archive/rake.md").exists()
        assert "completed: 2030" not in read(here, "tasks/rake.md")
    else:
        assert not (here / "tasks/rake.md").exists()
        assert "completed: 2030-03-10" in read(here, "tasks/archive/rake.md")
    in_step(here, there)


def test_notes_merge_in_different_places_and_ask_in_the_same(copies):
    here, there = copies
    dig = FILES["tasks/dig.md"]
    write(here, "tasks/dig.md", dig.replace("one", "ONE"))
    write(there, "tasks/dig.md", dig.replace("five", "FIVE"))
    send(there)
    assert sync(here) == []
    assert read(here, "tasks/dig.md").endswith("ONE\ntwo\nthree\nfour\nFIVE\n")

    git(there, "pull", "-q")
    write(here, "tasks/dig.md", read(here, "tasks/dig.md") + "from here\n")
    write(there, "tasks/dig.md", read(there, "tasks/dig.md") + "from there\n")
    send(there)
    [question] = sync(here)
    assert question["field"] == "note" and question["both"]
    assert sync(here, {question["id"]: "both"}.get) == []
    assert read(here, "tasks/dig.md").endswith("FIVE\nfrom here\nfrom there\n")
    in_step(here, there)


def test_a_changed_file_stays_when_the_other_side_removed_it(copies):
    here, there = copies
    (here / "tasks/rake.md").unlink()
    write(there, "tasks/rake.md", rake(project="lawn"))
    send(there)
    assert sync(here) == []
    assert "lawn" in read(here, "tasks/rake.md")
    in_step(here, there)


def test_two_new_tasks_of_one_name_both_stay(copies):
    here, there = copies
    write(here, "tasks/seeds.md", text(title="Seeds", project="here"))
    write(here, ".bregma/order.json", '["seeds.md", "rake.md"]\n')
    write(there, "tasks/seeds.md", text(title="Seeds", project="there"))
    write(there, ".bregma/order.json", '["rake.md", "dig.md"]\n')
    send(there)
    assert sync(here) == []
    assert "there" in read(here, "tasks/seeds.md") and "here" in read(here, "tasks/seeds-2.md")
    assert json.loads(read(here, ".bregma/order.json")) == ["seeds-2.md", "rake.md", "dig.md"]
    in_step(here, there)


def test_a_file_that_is_no_task_is_asked_about_as_a_whole(copies):
    here, there = copies
    write(here, "tasks/README.md", "Here\n")
    write(there, "tasks/README.md", "There\n")
    send(there)
    [question] = sync(here)
    assert (question["field"], question["here"], question["there"]) == ("file", "Here\n", "There\n")
    assert sync(here, {question["id"]: "there"}.get) == []
    assert read(here, "tasks/README.md") == "There\n"


def test_settings_of_both_sides_stay(copies):
    here, there = copies
    base = json.loads(SETTINGS)
    write(here, ".bregma/workspace.json", json.dumps(base | {"theme": {"base": "teal"}}))
    write(
        there, ".bregma/workspace.json", json.dumps(base | {"theme": {"base": "slate", "zoom": 110}, "x": 1})
    )
    send(there)
    assert sync(here) == []
    assert json.loads(read(here, ".bregma/workspace.json")) == base | {
        "theme": {"base": "teal", "zoom": 110},
        "x": 1,
    }
    in_step(here, there)


def test_a_damaged_settings_file_stops_the_merge(copies):
    here, there = copies
    write(here, ".bregma/order.json", '["rake.md"]')
    write(there, ".bregma/order.json", "[")
    send(there)
    with pytest.raises(SyncProblem) as problem:
        sync(here)
    assert problem.value.code == "conflict" and problem.value.files == [".bregma/order.json"]
    assert read(here, ".bregma/order.json") == '["rake.md"]'


def test_other_files_that_meet_are_named_and_nothing_is_touched(copies):
    here, there = copies
    write(here, "notes/beds.md", "here\n")
    commit(here)
    write(here, "tasks/rake.md", rake(priority="critical"))
    write(there, "notes/beds.md", "there\n")
    send(there)
    with pytest.raises(SyncProblem) as problem:
        sync(here)
    assert problem.value.code == "conflict" and problem.value.files == ["notes/beds.md"]
    assert read(here, "notes/beds.md") == "here\n" and git(here, "status", "--porcelain") == ""


@pytest.mark.parametrize("ignored", [False, True])
@pytest.mark.parametrize("path", ["notes/beds.md", "notes/fresh.md"])
def test_uncommitted_work_is_never_written_over(copies, path, ignored):
    here, there = copies
    if ignored:
        write(here, ".git/info/exclude", "notes/fresh.md\n")
    write(there, path, "there\n")
    write(there, "tasks/dig.md", text(title="Dig deeper"))
    send(there)
    write(here, path, "mine, not committed")
    write(here, "tasks/rake.md", rake(priority="critical"))
    with pytest.raises(SyncProblem) as problem:
        sync(here)
    assert problem.value.code == "blocked" and problem.value.files == [path]
    assert read(here, path) == "mine, not committed"
    assert "Dig deeper" not in read(here, "tasks/dig.md")


def test_a_task_saved_by_an_editor_in_between_is_not_lost(copies, monkeypatch):
    here, there = copies
    write(there, "tasks/rake.md", rake(project="lawn"))
    send(there)
    real, times = Copy.bring_in, []

    def late(self, answer):
        if not times:
            write(here, "tasks/rake.md", rake(priority="critical"))
        times.append(1)
        return real(self, answer)

    monkeypatch.setattr(Copy, "bring_in", late)
    assert sync(here) == [] and len(times) == 2
    assert read(here, "tasks/rake.md") == rake(priority="critical", project="lawn")


def test_a_push_that_comes_too_late_is_tried_again(copies, monkeypatch):
    here, there = copies
    write(here, "tasks/rake.md", rake(priority="critical"))
    real, times = Copy.push, []

    def late(self, commit):
        if not times:
            write(there, "tasks/dig.md", text(title="Dig deeper"))
            send(there)
        times.append(1)
        return real(self, commit)

    monkeypatch.setattr(Copy, "push", late)
    assert sync(here) == [] and len(times) == 2
    in_step(here, there)


def test_what_is_not_set_up_is_said(copies, tmp_path, monkeypatch):
    here, there = copies

    def code(root):
        with pytest.raises(SyncProblem) as problem:
            sync(root)
        return problem.value.code

    (tmp_path / "plain").mkdir()
    assert code(tmp_path / "plain") == "setup"
    assert code(here / "tasks") == "setup"
    git(here, "checkout", "-q", "-b", "side")
    assert code(here) == "setup"
    git(here, "checkout", "-q", "--detach")
    assert code(here) == "setup"
    git(here, "checkout", "-q", "main")
    write(here, ".git/MERGE_HEAD", git(here, "rev-parse", "HEAD") + "\n")
    assert code(here) == "busy"
    (here / ".git/MERGE_HEAD").unlink()
    write(here, "tasks/rake.md", rake(priority="critical"))
    write(here, ".git/index.lock", "")
    assert code(here) == "busy"
    (here / ".git/index.lock").unlink()
    git(here, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    assert code(here) == "failed"
    monkeypatch.setenv("PATH", str(tmp_path))
    assert code(here) == "setup"


def test_a_copy_that_does_not_answer_is_given_up(copies, monkeypatch, tmp_path):
    here, _ = copies
    slow = write(tmp_path, "slow.sh", "#!/bin/sh\nsleep 30\n")
    slow.chmod(0o755)
    git(here, "remote", "set-url", "origin", "ssh://garden.example/x.git")
    git(here, "config", "core.sshCommand", str(slow))
    monkeypatch.setattr(runner, "NETWORK_SECONDS", 0.3)
    with pytest.raises(SyncProblem) as problem:
        sync(here)
    assert problem.value.code == "offline"


def test_a_refused_sign_in_is_said(copies, tmp_path):
    here, _ = copies
    script = "#!/bin/sh\necho 'robin@garden: Permission denied (publickey).' >&2\nexit 255\n"
    refuse = write(tmp_path, "refuse.sh", script)
    refuse.chmod(0o755)
    git(here, "remote", "set-url", "origin", "ssh://garden.example/x.git")
    git(here, "config", "core.sshCommand", str(refuse))
    with pytest.raises(SyncProblem) as problem:
        sync(here)
    assert problem.value.code == "refused"

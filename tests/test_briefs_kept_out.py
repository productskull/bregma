"""What must never reach the model, and briefs that meet from two computers."""

import json
import subprocess
import unicodedata

import pytest
from conftest import TODAY, write_settings
from sync_helpers import SETTINGS, git, pair, rake, send, write
from task_helpers import store
from test_briefs import BRIEF, Model, go, material, task

from bregma import engine
from bregma.briefs import BriefError, gather, keep, show
from bregma.briefs.run import Run, job
from bregma.sync.git import GitError
from bregma.sync.run import sync

NFD = unicodedata.normalize("NFD", "notes/tagebüch")


@pytest.mark.parametrize(
    ("never", "folder", "link"),
    [
        ("notes/journal", "notes/journal", "Notes/Journal/day.md"),
        ("notes/journal/day.md", "notes/journal", "notes/journal/day.MD"),
        ("Notes/Journal/", "notes/journal", "notes/journal/day.md"),
        (unicodedata.normalize("NFC", NFD), NFD, f"{NFD}/day.md"),
        ("notes", "notes/journal", "notes/journal/day.md"),
    ],
)
def test_never_holds_however_the_name_is_written(garden, never, folder, link):
    write_settings(garden, {"brief": {"never": [never]}})
    (garden / folder).mkdir(parents=True)
    (garden / folder / "day.md").write_text("SECRET")
    task(garden, note=f"[a]({link}) `{link}` {link}")
    assert "SECRET" not in material(garden).text


@pytest.mark.parametrize("ignorecase", ["true", "false"])
def test_what_git_ignores_holds_however_the_name_is_written(garden, ignorecase):
    subprocess.run(["git", "init", "-q", str(garden)], check=True)
    subprocess.run(["git", "-C", str(garden), "config", "core.ignorecase", ignorecase], check=True)
    (garden / "private").mkdir()
    (garden / "private" / "x.md").write_text("SECRET")
    (garden / ".gitignore").write_text("private/\n")
    task(garden, note="[a](Private/x.md) [b](private/X.md)")
    assert "SECRET" not in material(garden).text


def test_when_git_cannot_say_nothing_else_is_read(garden, monkeypatch):
    (garden / "notes.md").write_text("SECRET")
    task(garden, note="notes.md")
    assert "SECRET" in material(garden).text
    (garden / ".git").mkdir()

    def refuse(*args, **how):
        raise GitError(128, b"", "dubious ownership")

    monkeypatch.setattr(gather.Git, "run", refuse)
    with pytest.raises(BriefError):
        material(garden)


def test_a_task_that_is_kept_out_is_never_sent(garden):
    write_settings(garden, {"brief": {"never": ["tasks/pond.md", "notes/journal"]}})
    task(garden, note="SECRET")
    (garden / "notes" / "journal").mkdir(parents=True)
    (garden / "notes" / "journal" / "d.md").write_text("---\ntitle: D\nstatus: in-progress\n---\nSECRET")
    (garden / "tasks" / "linked.md").symlink_to(garden / "notes" / "journal" / "d.md")
    task(garden, "rake.md", title="Rake")
    run = Run(garden, Model(BRIEF), TODAY)
    assert run.in_today() == ["rake.md"]
    verdicts, model = go(garden, names=("pond.md", "linked.md", "rake.md"))
    assert verdicts == {"pond.md": "failed", "linked.md": "failed", "rake.md": "brief"}
    assert not any("SECRET" in prompt for prompt in model.asked)
    assert "keep it out" in job(garden).progress()["failed"]["pond.md"]


def test_a_change_in_a_part_that_was_cut_is_noticed(garden):
    (garden / "long.md").write_text("a" * 30_000)
    task(garden, note="long.md")
    first = material(garden).mark
    (garden / "long.md").write_text("a" * 15_000 + "b" + "a" * 14_999)
    assert material(garden).mark != first


def test_a_run_that_breaks_says_so(garden, monkeypatch):
    task(garden)
    monkeypatch.setattr(Run, "_all", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        go(garden)
    said = job(garden).progress()
    assert "unexpectedly" in said["problem"]["message"] and said["running"] is None


def test_a_task_that_goes_away_stops_no_other(garden):
    task(garden)
    assert go(garden, names=("gone.md", "pond.md"))[0] == {"gone.md": "failed", "pond.md": "brief"}


def test_briefs_stay_while_the_tasks_folder_is_away(garden):
    task(garden)
    go(garden)
    (garden / "tasks").rename(garden / "elsewhere")
    Run(garden, Model(engine.Failed("x")), TODAY).go(["pond.md"])
    assert keep.load(garden, "pond.md") is not None


def test_broken_settings_do_not_hide_a_brief(garden):
    task(garden)
    go(garden)
    write_settings(garden, {"brief": "x"})
    assert show.one(garden, store(garden), "pond.md")["brief"]["start"] == BRIEF["start"]


@pytest.mark.parametrize("date", ["2030-12-12", "2031-12-31", "2030-05-31"])
def test_a_wrong_day_beside_right_words_is_no_deadline(garden, date):
    task(garden, note="File it before 31.12.2030.")
    go(garden, BRIEF | {"deadline": {"date": date, "quote": "before 31.12.2030"}})
    assert keep.load(garden, "pond.md")["deadline"] is None


# two computers ----------------------------------------------------------------------------------

PATH = ".bregma/briefs/rake.json"


def brief(day, words):
    return json.dumps({"schema": 1, "at": f"2030-01-0{day}T10:00:00+01:00", "stands": words})


@pytest.mark.parametrize(
    ("base", "here", "there", "left"),
    [
        (None, None, 3, "there"),
        (None, 2, 3, "there"),
        (None, 3, 2, "here"),
        (1, 2, 3, "there"),
        (1, 4, 3, "here"),
        (1, 1, 3, "there"),
        (1, None, 3, "there"),
    ],
)
def test_briefs_of_two_copies_never_stop_the_sync(tmp_path, monkeypatch, base, here, there, left):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Robin")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "robin@example.org")
    files = {"tasks/rake.md": rake(), ".bregma/workspace.json": SETTINGS}
    if base:
        files[PATH] = brief(base, "base")
    mine, other = pair(tmp_path, files)
    write(mine, "tasks/a.md", rake(title="A"))
    if here and here != base:
        write(mine, PATH, brief(here, "here"))
    elif base and not here:
        (mine / PATH).unlink()
    write(other, PATH, brief(there, "there"))
    send(other)
    assert sync(mine) == []
    assert json.loads((mine / PATH).read_text())["stands"] == left
    assert git(mine, "ls-files", ".bregma").split() == [PATH, ".bregma/workspace.json"]

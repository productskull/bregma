"""Section 9 of TASKS.md with `sync.everything`: the whole folder goes along."""

import json

import pytest
from sync_helpers import git, pair, rake, send, write
from test_sync import in_step, person, read  # noqa: F401

from bregma.sync import run
from bregma.sync.git import SyncProblem

ALL = json.dumps({"sync": {"git": True, "everything": True}})


@pytest.fixture
def copies(tmp_path):
    files = {
        "tasks/rake.md": rake(),
        "notes/beds.md": "beds\n",
        ".gitignore": ".env\n",
        ".bregma/workspace.json": ALL,
    }
    return pair(tmp_path, files)


def test_new_changed_and_removed_files_anywhere_are_sent(copies):
    here, there = copies
    write(here, "wiki/projects/pond.md", "# Pond\n")
    write(here, "sources/2030/03/a/original.md", "words\n")
    write(here, "tasks/rake.md", rake(priority="critical"))
    (here / "notes/beds.md").unlink()
    assert run.sync(here) == []
    in_step(here, there)
    assert read(there, "wiki/projects/pond.md") == "# Pond\n" and not (there / "notes/beds.md").exists()
    assert git(here, "log", "-1", "--format=%s") == "Changes from Bregma"


def test_what_is_ignored_stays_here(copies):
    here, there = copies
    write(here, ".env", "KEY=1\n")
    write(here, "notes/new.md", "new\n")
    assert run.sync(here) == []
    git(there, "pull", "-q")
    assert (there / "notes/new.md").exists() and not (there / ".env").exists()


def test_a_note_changed_on_both_sides_is_named_and_both_stay(copies):
    here, there = copies
    write(here, "notes/beds.md", "here\n")
    write(there, "notes/beds.md", "there\n")
    send(there)
    with pytest.raises(SyncProblem) as err:
        run.sync(here)
    assert err.value.code == "conflict" and err.value.files == ["notes/beds.md"]
    assert read(here, "notes/beds.md") == "here\n"


def test_a_file_that_is_too_large_stops_it_before_a_commit(copies, monkeypatch):
    here, _ = copies
    monkeypatch.setattr(run, "TOO_LARGE", 100)
    before = git(here, "rev-parse", "HEAD")
    write(here, "sources/film.mov", "x" * 101)
    with pytest.raises(SyncProblem) as err:
        run.sync(here)
    assert err.value.files == ["sources/film.mov"] and git(here, "rev-parse", "HEAD") == before

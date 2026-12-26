"""`bregma setup FOLDER --update`, and knowing without a network that a workspace is behind."""

import json
import shutil

import pytest

from bregma import __version__, cli
from bregma.setup import plan as plans
from bregma.setup import system

BRIEF = ".claude/skills/meeting-brief/SKILL.md"
TASK = "templates/task.md"


@pytest.fixture(params=list(plans.LANGUAGES))
def shed(tmp_path, request, capsys):
    root = (tmp_path / "shed").resolve()
    assert cli.main(["setup", str(root), "--yes", "--language", request.param]) == 0
    capsys.readouterr()
    return root


@pytest.fixture
def newer(tmp_path, monkeypatch):
    """The next version of these templates, in every language."""

    def bring(*names):
        folder = tmp_path / f"after-{plans.TEMPLATES.name}"
        shutil.copytree(plans.TEMPLATES, folder)
        for language in plans.LANGUAGES:
            for name in names:
                path = folder / language / name
                path.write_text(path.read_text("utf-8") + "\nMore.\n", "utf-8")
        monkeypatch.setattr(plans, "TEMPLATES", folder)

    return bring


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def update(root, *options):
    return cli.main(["setup", str(root), "--update", *options])


def change(root, work):
    path = root / ".bregma/workspace.json"
    data = json.loads(path.read_text())
    work(data)
    path.write_text(json.dumps(data))


def test_untouched_files_are_renewed_and_changed_ones_only_named(shed, newer, capsys):
    (shed / TASK).write_text("mine")
    assert not plans.behind(shed)
    newer("skill-meeting-brief.md", "task.md", "me.md")
    before = tree(shed)
    assert plans.behind(shed) and tree(shed) == before
    assert update(shed, "--yes") == 0
    out = capsys.readouterr().out
    assert BRIEF in out.split("Changed by you")[0] and TASK in out.split("Changed by you")[1]
    changed = {name for name, data in tree(shed).items() if data != before[name]}
    assert changed == {BRIEF, ".bregma/workspace.json"}
    assert not plans.behind(shed)  # what the person changed does not nag


def test_it_asks_once_and_writes_only_after_a_yes(shed, newer, monkeypatch):
    newer("skill-meeting-brief.md")
    before, asked = tree(shed), []
    monkeypatch.setattr("builtins.input", lambda words: asked.append(words) or "n")
    assert update(shed) == 0
    assert len(asked) == 1 and tree(shed) == before
    monkeypatch.setattr("builtins.input", lambda words: "y")
    assert update(shed) == 0
    assert (shed / BRIEF).read_text().endswith("\nMore.\n")


def test_nothing_new_asks_nothing(shed, capsys):
    before = tree(shed)
    assert update(shed) == 0
    assert "up to date" in capsys.readouterr().out and tree(shed) == before


def test_a_new_skill_comes_and_a_deleted_one_stays_away(shed, newer):
    (shed / BRIEF).unlink()
    assert not plans.behind(shed)
    newer("skill-meeting-brief.md")
    assert not plans.behind(shed)
    other = ".claude/skills/weekly-reset/SKILL.md"
    (shed / other).unlink()
    change(shed, lambda data: data["setup"]["files"].pop(other))  # as if it was not there yet
    assert plans.behind(shed)
    assert update(shed, "--yes") == 0
    assert (shed / other).exists() and not (shed / BRIEF).exists()


def test_a_start_page_that_was_deleted_does_not_count(shed):
    (shed / "me.md").unlink()
    assert not plans.behind(shed)
    assert update(shed, "--yes") == 0
    assert not (shed / "me.md").exists()


def test_files_without_a_mark_are_named_once_and_marked_when_they_are_the_same(shed, newer, capsys):
    change(shed, lambda data: data["setup"].pop("files"))
    newer("skill-meeting-brief.md")
    before = tree(shed)
    assert not plans.behind(shed)
    again = ["setup", str(shed), "--yes"]
    assert cli.main(again) == 0
    named = capsys.readouterr().out.split("From an older Bregma")[1].split("Already there")[0]
    assert BRIEF in named and TASK not in named
    marks = json.loads((shed / ".bregma/workspace.json").read_text())["setup"]["files"]
    assert marks[BRIEF] == "" and len(marks[TASK]) == 16
    assert cli.main(again) == 0
    assert "From an older Bregma" not in capsys.readouterr().out
    assert cli.main(["setup", str(shed), "--show", BRIEF]) == 0
    assert capsys.readouterr().out.endswith("\nMore.\n")
    after = tree(shed)
    assert {name for name in after if after[name] != before[name]} == {".bregma/workspace.json"}
    newer("task.md")  # the marked one is renewed from now on
    assert plans.behind(shed)


def test_an_older_bregma_puts_nothing_back(shed, newer, capsys):
    """Two computers with the same workspace, and only one has the newer version yet."""
    newer("skill-meeting-brief.md")
    change(shed, lambda data: data["setup"].update(version="999.0.0"))
    before = tree(shed)
    assert not plans.behind(shed)
    assert update(shed, "--yes") == 0
    assert "newer than this one" in capsys.readouterr().out and tree(shed) == before
    assert cli.main(["setup", str(shed), "--yes"]) == 0
    assert (shed / BRIEF).read_bytes() == before[BRIEF]
    assert json.loads((shed / ".bregma/workspace.json").read_text())["setup"]["version"] == "999.0.0"


def test_nothing_is_guessed_about_the_person(shed, monkeypatch):
    """Only setup with its questions looks at this computer."""
    monkeypatch.setattr(system, "person", lambda: pytest.fail("asked the system"))
    monkeypatch.setattr(system, "language", lambda known: pytest.fail("asked the system"))
    assert not plans.behind(shed)
    assert update(shed) == 0


def test_a_folder_setup_did_not_make_is_never_behind(garden, capsys):
    before = tree(garden)
    assert not plans.behind(garden) and not plans.behind(garden / "nowhere")
    assert update(garden, "--yes") == 2
    assert "was not made with setup" in capsys.readouterr().err and tree(garden) == before


def test_damaged_settings_and_links_outside_are_not_behind(shed, newer, tmp_path):
    newer("skill-meeting-brief.md")
    shutil.rmtree(shed / "templates")
    (shed / "templates").symlink_to(tmp_path)
    assert not plans.behind(shed)
    (shed / ".bregma/workspace.json").write_text("{")
    assert not plans.behind(shed)
    assert update(shed, "--yes") == 2


def test_the_version_is_kept_with_the_marks(shed):
    assert json.loads((shed / ".bregma/workspace.json").read_text())["setup"]["version"] == __version__

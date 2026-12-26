import json
import shutil

import pytest
from conftest import BASE, PORT, TODAY
from starlette.testclient import TestClient

from bregma import __version__, cli, workspace
from bregma.server import signin
from bregma.server.app import create_app
from bregma.setup import plan as plans
from bregma.setup import system
from bregma.tasks.frontmatter import Doc

SKILLS = (
    "bregma",
    "build-tool",
    "get-started",
    "goals",
    "meeting-brief",
    "meeting-notes",
    "plan-day",
    "weekly-reset",
)


@pytest.fixture
def shed(tmp_path):
    return (tmp_path / "shed").resolve()


def setup(root, *options):
    return cli.main(["setup", str(root), "--yes", *options])


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def settings(root):
    return json.loads((root / ".bregma/workspace.json").read_text())


def answer(monkeypatch, *given):
    """Answers the questions in turn, then has no more to say."""
    left = iter(given)

    def reply(_):
        try:
            return next(left)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", reply)


def test_a_new_folder_gets_everything(shed):
    assert setup(shed) == 0
    folders = {p.name for p in shed.iterdir() if p.is_dir()}
    wanted = set(workspace.FOLDER_KEYS) - {"people", "reference"}  # the wiki holds them
    assert folders == {*wanted, "templates", ".bregma", ".claude"}
    assert (shed / "tasks/archive").is_dir()
    assert set(tree(shed)) == {
        "AGENTS.md",
        "CLAUDE.md",
        "where-to-look.md",
        ".bregma/workspace.json",
        "me.md",
        "goals.md",
        ".gitignore",
        *(f".claude/skills/{n}/SKILL.md" for n in SKILLS),
        *(f"templates/{n}.md" for n in ("task", "project", "meeting", "decision", "role-log")),
    }
    saved = settings(shed)
    made = saved["setup"].pop("files")
    assert set(made) == set(tree(shed)) - {
        "me.md", "goals.md", ".gitignore", "where-to-look.md", ".bregma/workspace.json",
    }  # fmt: skip
    assert saved == {
        "schema": 1,
        "name": "shed",
        "language": "en",
        "theme": {"base": "slate"},
        "setup": {"without": [], "version": __version__},
    }
    assert workspace.load(shed).problems == []


@pytest.mark.parametrize("language", plans.LANGUAGES)
@pytest.mark.parametrize("person", ["", "Robin"])
def test_no_marks_are_left_in_any_language(shed, language, person):
    assert setup(shed, "--language", language, "--person", person) == 0
    for name, data in tree(shed).items():
        text = data.decode()
        assert not plans.BLANK.search(text) and not plans.ONLY_WITH.search(text), name
    assert ("Robin" in (shed / "AGENTS.md").read_text()) == bool(person)


def test_every_language_has_the_same_files_and_marks():
    assert {p.name for p in plans.TEMPLATES.iterdir()} == set(plans.LANGUAGES)
    marks = {}
    for language in plans.LANGUAGES:
        folder = plans.TEMPLATES / language
        assert {p.name for p in folder.iterdir()} == set(plans.FILES)
        for name in plans.FILES:
            text = (folder / name).read_text("utf-8")
            found = sorted(m[0] for r in (plans.BLANK, plans.ONLY_WITH) for m in r.finditer(text))
            assert marks.setdefault(name, found) == found


def test_own_files_are_never_changed(shed):
    (shed / "templates").mkdir(parents=True)
    (shed / "AGENTS.md").write_text("mine")
    (shed / "CLAUDE.md").symlink_to("AGENTS.md")
    (shed / "templates/task.md").write_text("")
    assert setup(shed) == 0
    assert (shed / "AGENTS.md").read_text() == "mine"
    assert (shed / "CLAUDE.md").is_symlink()
    assert (shed / "templates/task.md").read_text() == ""
    assert (shed / "templates/project.md").exists()


def test_a_second_run_adds_only_what_is_missing(shed):
    assert setup(shed, "--language", "de", "--without", "people,tools", "--person", "Robin") == 0
    first = tree(shed)
    (shed / "templates/project.md").unlink()
    assert setup(shed) == 0
    assert tree(shed) == first
    assert not (shed / "people").exists()


def test_left_out_folders_take_their_templates_and_lines_along(shed):
    assert setup(shed, "--without", "projects, notes, wiki") == 0
    text = (shed / "AGENTS.md").read_text()
    assert "projects" not in text and "notes/" not in text and "people/" in text
    names = {p.name for p in (shed / "templates").iterdir()}
    assert names == {"task.md", "person.md"}
    assert {p.name for p in (shed / ".claude/skills").iterdir()} == {"bregma", "build-tool", "get-started"}
    assert "wiki" not in text and not (shed / "sources").exists() and not (shed / "where-to-look.md").exists()


def test_with_a_wiki_the_rules_say_where_to_start(shed):
    assert setup(shed) == 0
    text = (shed / "AGENTS.md").read_text()
    assert "`wiki/index.md`" in text and "Sort it into" not in text and "reference/" not in text


def test_people_that_are_there_already_stay_in_use(shed):
    (shed / "people").mkdir(parents=True)
    assert setup(shed) == 0
    assert "`people/`" in (shed / "AGENTS.md").read_text() and (shed / "templates/person.md").exists()


@pytest.mark.parametrize("given", ["tasks", "cellar"])
def test_what_cannot_be_left_out_is_refused(shed, capsys, given):
    assert setup(shed, "--without", given) == 2
    assert "Nothing was written." in capsys.readouterr().err
    assert not shed.exists()


def test_mapped_names_are_used_and_other_settings_stay(shed):
    (shed / ".bregma").mkdir(parents=True)
    given = {
        "folders": {"tasks": "todo", "reference": "lookup"},
        "tasks": {"fields": {"status": "state"}, "archive": "old"},
        "theme": {"base": "teal", "zoom": 110},
        "beds": 3,
    }
    (shed / ".bregma/workspace.json").write_text(json.dumps(given))
    assert setup(shed, "--without", "wiki") == 0
    assert (shed / "todo/old").is_dir() and (shed / "lookup/glossary.md").exists()
    assert not (shed / "tasks").exists()
    assert "state: open" in (shed / "templates/task.md").read_text()
    assert "`todo/old/`" in (shed / "AGENTS.md").read_text()
    after = settings(shed)
    assert {k: after[k] for k in given} == given


def test_a_hue_of_ones_own_stays(shed):
    (shed / ".bregma").mkdir(parents=True)
    (shed / ".bregma/workspace.json").write_text('{"theme": {"base": "custom", "hue": 40}}')
    assert setup(shed) == 0
    assert settings(shed)["theme"] == {"base": "custom", "hue": 40}


def test_damaged_settings_stop_it(shed, capsys):
    (shed / ".bregma").mkdir(parents=True)
    (shed / ".bregma/workspace.json").write_text("{")
    before = tree(shed)
    assert setup(shed) == 2
    assert "damaged" in capsys.readouterr().err
    assert tree(shed) == before and not (shed / "tasks").exists()


@pytest.mark.parametrize("name", ["people", "templates", "tasks", ".bregma"])
def test_nothing_is_written_through_a_link_that_leads_outside(shed, tmp_path, name):
    outside = tmp_path / "outside"
    outside.mkdir()
    shed.mkdir()
    (shed / name).symlink_to(outside)
    assert setup(shed) == 2
    assert list(outside.iterdir()) == []
    assert [p.name for p in shed.iterdir()] == [name]


def test_a_file_where_a_folder_belongs_stops_it(shed):
    shed.mkdir()
    (shed / "notes").write_text("a file")
    assert setup(shed) == 2
    assert set(tree(shed)) == {"notes"}


def test_a_file_that_appears_meanwhile_is_left_alone(shed):
    plan = plans.make(shed, plans.Answers("Shed"))
    shed.mkdir()
    (shed / "AGENTS.md").write_text("mine")
    assert plans.write(plan) == ["AGENTS.md"]
    assert (shed / "AGENTS.md").read_text() == "mine"
    assert not list(shed.rglob("*.tmp"))


def test_a_task_from_the_template_is_a_task(shed, web):
    assert setup(shed, "--person", "Robin: the {{name}}") == 0
    template = (shed / "templates/task.md").read_bytes()
    assert Doc.parse(template) is not None
    (shed / "tasks/rake.md").write_bytes(template.replace(b"title:", b"title: Rake", 1))
    app = create_app(shed, web=web, port=PORT, today=lambda: TODAY)
    with TestClient(app, base_url=BASE) as client:
        state = app.state
        client.get(f"/login?token={signin.new_link(state.secret.key(), PORT, state.links.server)}")
        [task] = client.get("/api/v1/tasks").json()["tasks"]
    assert (task["title"], task["status"], task["priority"]) == ("Rake", "open", "untriaged")
    assert task["assignee"] == ["Robin: the {{name}}"]


def test_questions_keep_asking_and_write_after_a_yes(shed, monkeypatch, capsys):
    answer(monkeypatch, "Tool shed", "Robin", "fr", "de", "cellar", "tools", "teal", "n", "y")
    assert cli.main(["setup", str(shed)]) == 0
    assert "The language must be one of en, de." in capsys.readouterr().out
    saved = settings(shed)
    assert (saved["name"], saved["person"], saved["language"]) == ("Tool shed", "Robin", "de")
    assert saved["setup"]["without"] == ["tools"] and saved["theme"] == {"base": "teal"}
    assert not (shed / ".git").exists()


@pytest.mark.parametrize("given", [["", "", "", "", "", "", "n"], ["", ""], []])
def test_without_a_yes_nothing_is_written(shed, monkeypatch, given):
    answer(monkeypatch, *given)
    cli.main(["setup", str(shed)])
    assert not shed.exists()


def test_git_is_started_once_and_nothing_is_committed(shed):
    assert setup(shed, "--git") == 0
    assert (shed / ".git/HEAD").exists()
    assert not list((shed / ".git/refs/heads").iterdir())
    assert setup(shed / "inner", "--git") == 0
    assert not (shed / "inner/.git").exists()


def test_names_with_line_breaks_are_refused(shed):
    assert setup(shed, "--name", "a\nb") == 2
    assert not shed.exists()


# A newer Bregma brings newer files -------------------------------------------------------------

BRIEF = ".claude/skills/meeting-brief/SKILL.md"


@pytest.fixture
def newer(tmp_path, monkeypatch):
    """The next version of the templates."""

    def bring(*names):
        folder = tmp_path / "newer"
        shutil.copytree(plans.TEMPLATES, folder, dirs_exist_ok=True)
        for name in names:
            path = folder / "en" / name
            path.write_text(path.read_text("utf-8") + "\nMore.\n", "utf-8")
        monkeypatch.setattr(plans, "TEMPLATES", folder)

    return bring


def test_a_file_nobody_changed_gets_the_newer_version(shed, newer, capsys):
    assert setup(shed) == 0
    newer("skill-meeting-brief.md", "AGENTS.md")
    assert setup(shed) == 0
    assert "Updated, nobody changed them" in capsys.readouterr().out
    assert (shed / BRIEF).read_text().endswith("\nMore.\n")
    assert (shed / "AGENTS.md").read_text().endswith("\nMore.\n")
    before = tree(shed)
    assert setup(shed) == 0
    assert tree(shed) == before and "Updated, nobody" not in capsys.readouterr().out


def test_a_file_the_person_changed_stays_and_the_newer_one_can_be_seen(shed, newer, capsys):
    assert setup(shed) == 0
    (shed / BRIEF).write_text("mine")
    assert setup(shed) == 0
    assert "newer version" not in capsys.readouterr().out
    newer("skill-meeting-brief.md")
    assert setup(shed) == 0
    assert "Changed by you" in capsys.readouterr().out
    assert (shed / BRIEF).read_text() == "mine"
    assert cli.main(["setup", str(shed), "--show", BRIEF]) == 0
    assert capsys.readouterr().out.endswith("\nMore.\n")
    assert (shed / BRIEF).read_text() == "mine"
    assert cli.main(["setup", str(shed), "--show", "me.md"]) == 2


def test_pages_that_belong_to_the_person_are_never_updated(shed, newer, capsys):
    assert setup(shed) == 0
    before = (shed / "me.md").read_bytes(), (shed / "where-to-look.md").read_bytes()
    newer("me.md", "where-to-look.md")
    assert setup(shed) == 0
    assert "newer version" not in capsys.readouterr().out
    assert ((shed / "me.md").read_bytes(), (shed / "where-to-look.md").read_bytes()) == before


def test_a_workspace_from_before_keeps_its_files(shed, newer):
    assert setup(shed) == 0
    saved = settings(shed)
    del saved["setup"]["files"]
    (shed / ".bregma/workspace.json").write_text(json.dumps(saved))
    before = (shed / BRIEF).read_bytes()
    newer("skill-meeting-brief.md")
    assert setup(shed) == 0
    assert (shed / BRIEF).read_bytes() == before


def test_a_change_between_the_look_and_the_writing_is_kept(shed, newer):
    assert setup(shed) == 0
    newer("skill-meeting-brief.md")
    plan = plans.make(shed, plans.before(shed))
    (shed / BRIEF).write_text("mine")
    assert plans.write(plan) == [BRIEF]
    assert (shed / BRIEF).read_text() == "mine"


def test_a_link_is_not_updated_through(shed, newer, tmp_path):
    assert setup(shed) == 0
    outside = tmp_path / "elsewhere.md"
    outside.write_bytes((shed / BRIEF).read_bytes())
    (shed / BRIEF).unlink()
    (shed / BRIEF).symlink_to(shed / "copy.md")
    (shed / "copy.md").write_bytes(outside.read_bytes())
    newer("skill-meeting-brief.md")
    assert setup(shed) == 0
    assert (shed / "copy.md").read_bytes() == outside.read_bytes()


# What the computer knows -----------------------------------------------------------------------


def test_the_name_of_the_account_is_only_offered(shed, monkeypatch):
    monkeypatch.setattr(system, "person", lambda: "Robin Vale")
    answer(monkeypatch, "", "", "", "", "", "n", "y")
    assert cli.main(["setup", str(shed)]) == 0
    assert settings(shed)["person"] == "Robin Vale"
    text = (shed / "me.md").read_text()
    assert "**Name:** Robin Vale" in text and "Europe/Oslo" in text


def test_a_name_that_was_left_empty_is_not_offered_again(shed, monkeypatch):
    assert setup(shed, "--person", "Robin") == 0
    assert setup(shed, "--person", "") == 0
    monkeypatch.setattr(system, "person", lambda: "Somebody Else")
    assert plans.before(shed).person == ""

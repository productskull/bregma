import json

import pytest
from conftest import BASE, PORT, TODAY
from starlette.testclient import TestClient

from bregma import cli, workspace
from bregma.server import signin
from bregma.server.app import create_app
from bregma.setup import plan as plans
from bregma.tasks.frontmatter import Doc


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
        ".claude/skills/bregma/SKILL.md",
        *(f"templates/{n}.md" for n in ("task", "project", "meeting", "decision")),
    }
    assert settings(shed) == {
        "schema": 1,
        "name": "shed",
        "language": "en",
        "theme": {"base": "slate"},
        "setup": {"without": []},
    }
    assert workspace.load(shed).problems == []


@pytest.mark.parametrize("language", plans.LANGUAGES)
@pytest.mark.parametrize("person", ["", "Robin"])
def test_no_marks_are_left_in_any_language(shed, language, person):
    assert setup(shed, "--language", language, "--person", person) == 0
    for name, data in tree(shed).items():
        text = data.decode()
        assert "{{" not in text and "[[" not in text, name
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
    assert saved["setup"] == {"without": ["tools"]} and saved["theme"] == {"base": "teal"}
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

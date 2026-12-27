"""Tags on tasks, and groups for a while: `tag`, `view`, `clear-tag`."""

import json

import pytest
from conftest import write_settings
from task_helpers import make, put, store

from bregma import cli
from bregma.tasks import tags, views
from bregma.tasks.errors import Invalid


@pytest.fixture
def ask(garden, capsys, monkeypatch):
    write_settings(garden, {})
    monkeypatch.chdir(garden)

    def go(*args):
        code = cli.main(["task", *args, "--json"])
        return code, json.loads(capsys.readouterr().out)

    return go


def block(garden, name, folder="tasks"):
    return (garden / folder / name).read_text()


def test_one_way_to_write_a_tag():
    assert tags.split("[Groom/Calls, '#later', later]") == ["groom/calls", "later"]
    assert tags.checked(["Quick wins", "Büro"]) == ["quick-wins", "büro"]
    for bad in ("", "#", "a,b", "a]", "x" * 51):
        with pytest.raises(Invalid):
            tags.one(bad)


@pytest.mark.parametrize(
    "written",
    [
        "tags: [a, b]",
        "tags: a, b",
        "tags:\n  - a\n  - b",
        "tags:\n- a\n- 'b'",
        "tags: # mine\n  - A\n\n  - '#b'",
    ],
)
def test_every_form_is_read_and_only_its_lines_change(garden, written):
    put(garden, "rake.md", f"---\ntitle: Rake\n{written}\nown: x\n---\nNote\n")
    task = store(garden).get("rake.md")
    assert task.tags == ["a", "b"] and [o["key"] for o in task.other] == ["own"]
    before = block(garden, "rake.md")
    store(garden).change("rake.md", None, {"tags": ["a", "b"]})
    assert block(garden, "rake.md") == before
    store(garden).change("rake.md", None, {"tags": ["a", "no", "2030"]})
    after = block(garden, "rake.md")
    assert '[a, "no", "2030"]' in after and after.endswith("own: x\n---\nNote\n")
    assert store(garden).get("rake.md").tags == ["a", "no", "2030"]


@pytest.mark.parametrize(
    "written", ["tags:\n  - a\n  # why\n  - b", "tags:\n  a: 1", "tags:\n  - a: 1", "tags: |\n  a"]
)
def test_what_is_not_a_plain_list_is_left_alone(garden, written):
    put(garden, "rake.md", f"---\ntitle: Rake\n{written}\n---\n")
    before = block(garden, "rake.md")
    with pytest.raises(Invalid):
        store(garden).change("rake.md", None, {"tags": ["b"]})
    assert block(garden, "rake.md") == before


def test_a_workspace_that_uses_the_word_for_another_field_keeps_working(garden):
    write_settings(garden, {"tasks": {"fields": {"project": "tags"}}})
    make(garden, "rake.md", title="Rake", tags="beds")
    task = store(garden).get("rake.md")
    assert (task.project, task.tags) == ("beds", [])
    with pytest.raises(Invalid):
        store(garden).change("rake.md", None, {"tags": ["a"]})
    with pytest.raises(Invalid):
        store(garden).create({"title": "New", "tags": ["a"]})


def test_tag_and_untag_leave_the_other_tags(garden, ask):
    make(garden, "rake.md", title="Rake", tags="[own]")
    make(garden, "hoe.md", title="Hoe", priority="untriaged")
    assert ask("tag", "groom/now", "rake", "hoe")[0] == 0
    assert "tags: [own, groom/now]" in block(garden, "rake.md")
    # someone who tagged a task wants to see it, also before it is triaged
    found = ask("list", "--tag", "groom/now")[1]["tasks"]
    assert {t["name"] for t in found} == {"rake.md", "hoe.md"}
    assert ask("tag", "groom/now", "rake")[1]["results"][0]["undo"] is None
    ask("untag", "groom/now", "rake")
    assert "tags: [own]" in block(garden, "rake.md")
    code, out = ask("add", "Dig", "--tag", "own")
    assert code == 0 and out["task"]["tags"] == ["own"]


def test_a_view_for_groups(garden, ask):
    code, out = ask("view", "Grooming", "--tag", "groom/now", "--tag", "groom/drop")
    assert code == 0 and out["view"]["group"] == "tag" and out["link"] is None
    assert out["view"]["filters"]["tag"] == ["groom/now", "groom/drop"]
    assert ask("view", "grooming", "--tag", "x")[0] == 1  # never over a view by accident
    assert ask("view", "Grooming", "--tag", "x", "--replace")[1]["view"]["id"] == "grooming"
    assert ask("view", "Empty")[0] == 2
    names = [v["name"] for v in views.load(garden)["views"]]
    assert names == [*(v["name"] for v in views.defaults()), "Grooming"]
    assert ask("view", "Grooming", "--remove")[0] == 0
    assert views.load(garden)["views"] == views.defaults()


def test_clearing_takes_tags_and_views_away_and_nothing_else(garden, ask):
    make(garden, "rake.md", title="Rake", tags="[own, groom/now]")
    make(garden, "hoe.md", title="Hoe", tags="[groomed]")
    make(garden, "dig.md", title="Dig", tags="[groom]")
    ask("done", "dig")
    ask("view", "Groom", "--tag", "groom/now")
    ask("view", "Both", "--tag", "groom/now", "--tag", "own")
    before = block(garden, "rake.md")

    code, out = ask("clear-tag", "groom", "--dry-run")
    assert code == 0 and out["undo"] is None and block(garden, "rake.md") == before
    assert out["views_removed"] == ["Groom"] and out["views_changed"] == ["Both"]
    assert len(views.load(garden)["views"]) == 7

    code, out = ask("clear-tag", "groom")
    assert code == 0 and {t["name"] for t in out["tasks"]} == {"rake.md", "dig.md"}
    assert "tags: [own]" in block(garden, "rake.md")
    assert "groom" not in block(garden, "dig.md", "tasks/archive")
    assert "status: done" in block(garden, "dig.md", "tasks/archive")
    assert {r["tag"] for r in ask("tags")[1]["tags"]} == {"own", "groomed"}
    assert [v["name"] for v in views.load(garden)["views"]][-1] == "Both"

    assert ask("undo", out["undo"])[0] == 0
    assert block(garden, "rake.md") == before
    assert ask("clear-tag", "nothing")[1]["tasks"] == []


def test_a_finished_task_takes_its_tag_out_of_the_list(garden, ask):
    make(garden, "dig.md", title="Dig", tags="[groom]")
    ask("done", "dig")
    assert ask("tags")[1]["tags"] == []


def test_views_saved_before_there_were_tags(garden):
    old = views.defaults()
    for view in old:
        del view["filters"]["tag"]
    assert views.validate(old) == views.defaults()

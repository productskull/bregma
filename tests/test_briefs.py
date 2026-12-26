"""Briefs: what is read, what is refused, what is kept. The model is a stand-in."""

import datetime as dt
import json
import subprocess
import sys

import pytest
from conftest import TODAY, write_settings

from bregma import cli, engine, workspace
from bregma.briefs import BriefError, keep, settings, show
from bregma.briefs.gather import Gatherer
from bregma.briefs.run import Run, job
from bregma.briefs.write import faults
from bregma.server import briefs_api
from bregma.sync import shared
from bregma.tasks import TaskStore

EMPTY = {
    "verdict": "clear", "why": "Short.", "stands": "", "start": "", "decide": "", "use": [], "careful": [],
    "question": "", "sources": [], "deadline": {"date": "", "quote": ""},
}  # fmt: skip
BRIEF = EMPTY | {
    "verdict": "brief", "why": "Long note.", "stands": "Kim, who builds the pond, sent an offer.",
    "start": "Call Kim and ask what the liner costs.", "sources": ["pond.md", "nowhere.md"],
}  # fmt: skip


class Model:
    """Answers in turn, the last one for ever, and keeps what it was asked."""

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def __call__(self, folder, model, prompt, schema):
        assert list(folder.iterdir()) == []
        self.asked.append(prompt)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer(prompt) if callable(answer) else answer


def task(root, name="pond.md", note="Kim sent an offer.", archive=False, **fields):
    fields = {"title": "Dig the pond", "status": "in-progress", **fields}
    folder = root / "tasks" / "archive" if archive else root / "tasks"
    folder.mkdir(exist_ok=True)
    head = "".join(f"{k}: {v}\n" for k, v in fields.items())
    (folder / name).write_text(f"---\n{head}---\n\n{note}\n")


def go(root, *answers, names=("pond.md",), **how):
    model = Model(*(answers or (BRIEF,)))
    return Run(root, model, TODAY).go(list(names), **how), model


def material(root, name="pond.md"):
    store = TaskStore(root, workspace.load(root), TODAY)
    return Gatherer(store, settings.load(root)).material(name)


def names(root):
    return [p.name for p in material(root).parts]


# what is read -----------------------------------------------------------------------------------


def test_the_files_a_note_names_are_read_in_its_order(garden):
    (garden / "notes").mkdir()
    for name in ("offer.md", "plan b.md", "beds.csv"):
        (garden / "notes" / name).write_text(name)
    task(garden, "liner.md", "About the liner.")
    task(garden, note="See [plan](<notes/plan b.md>), `notes/beds.csv`, notes/offer.md and [[liner]]. `x.md`")
    assert names(garden) == [
        "pond.md",
        "notes/plan b.md",
        "notes/beds.csv",
        "notes/offer.md",
        "tasks/liner.md",
    ]


def test_the_project_and_the_files_named_for_it(garden):
    write_settings(garden, {"brief": {"projects": {"Garden": ["reference/soil.md"]}}})
    (garden / "projects" / "garden").mkdir(parents=True)
    (garden / "projects" / "garden" / "README.md").write_text("Goal: a pond")
    (garden / "reference").mkdir()
    (garden / "reference" / "soil.md").write_text("Clay")
    task(garden, project="garden")
    assert names(garden) == ["pond.md", "reference/soil.md", "projects/garden/README.md"]


def test_what_is_never_read(garden, tmp_path):
    write_settings(garden, {"brief": {"never": ["notes/journal"]}})
    (tmp_path / "outside.md").write_text("SECRET")
    (garden / "notes" / "journal").mkdir(parents=True)
    (garden / "notes" / "journal" / "day.md").write_text("SECRET")
    (garden / ".env").write_text("SECRET")
    (garden / ".hidden").mkdir()
    (garden / ".hidden" / "x.md").write_text("SECRET")
    (garden / "link.md").symlink_to(tmp_path / "outside.md")
    (garden / "keys.pem").write_text("SECRET")
    (garden / "private.md").write_text("SECRET")
    (garden / ".gitignore").write_text("private.md\n")
    subprocess.run(["git", "init", "-q", str(garden)], check=True)
    named = "notes/journal/day.md .env .hidden/x.md link.md keys.pem private.md ../outside.md"
    note = " ".join(f"`{n}`" for n in named.split()) + f" [a]({tmp_path}/outside.md) [b](../outside.md)"
    task(garden, note=note)
    found = material(garden)
    assert [p.name for p in found.parts] == ["pond.md"]
    assert "SECRET" not in found.text


def test_long_files_are_cut_and_the_rest_is_named(garden):
    (garden / "notes").mkdir()
    for i in range(12):
        (garden / "notes" / f"n{i}.md").write_text(f"start {i} " + "x" * 30_000 + " end")
    task(garden, note=" ".join(f"notes/n{i}.md" for i in range(12)))
    found = material(garden)
    assert len(found.text) < 62_000
    assert (
        found.parts[1].cut
        and found.parts[1].text.startswith("start 0")
        and found.parts[1].text.endswith("end")
    )
    assert "notes/n11.md" in found.left_out


def test_the_mark_follows_what_matters(garden):
    (garden / "notes").mkdir()
    (garden / "notes" / "a.md").write_text("one")
    task(garden, note="notes/a.md")
    first = material(garden).mark
    task(garden, note="notes/a.md", status="waiting", priority="critical")
    assert material(garden).mark == first
    (garden / "notes" / "a.md").write_text("two")
    assert material(garden).mark != first


# the answer -------------------------------------------------------------------------------------


def test_a_brief_is_kept_beside_the_task_and_the_task_stays(garden):
    task(garden)
    before = (garden / "tasks" / "pond.md").read_bytes()
    verdicts, model = go(garden)
    assert verdicts == {"pond.md": "brief"}
    assert (garden / "tasks" / "pond.md").read_bytes() == before
    kept = json.loads((garden / ".bregma" / "briefs" / "pond.json").read_text())
    assert kept["stands"] == BRIEF["stands"] and kept["sources"] == ["pond.md"]
    assert "Kim sent an offer." in model.asked[0] and "10.03.2030" in model.asked[0]


def test_nothing_changed_asks_no_model(garden):
    task(garden)
    go(garden)
    assert len(go(garden)[1].asked) == 0
    assert len(go(garden, again=True)[1].asked) == 1
    task(garden, note="Kim called.")
    assert len(go(garden)[1].asked) == 1


def test_clear_and_ask_keep_no_brief(garden):
    task(garden)
    go(garden, BRIEF | {"verdict": "clear", "question": "What?"})
    kept = keep.load(garden, "pond.md")
    assert (kept["verdict"], kept["stands"], kept["question"]) == ("clear", "", "")
    go(garden, EMPTY | {"verdict": "ask", "question": "How big should it be?"}, again=True)
    assert keep.load(garden, "pond.md")["question"] == "How big should it be?"


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"stands": "word " * 90}, "words together"),
        ({"start": ""}, "start is empty"),
        ({"start": "Call Kim!"}, "exclamation"),
        ({"stands": "It is all in offer.md."}, "names a file"),
        ({"use": [{"what": "Shop", "text": "https://evil.example/x"}]}, "does not stand"),
        ({"verdict": "maybe"}, "verdict must be"),
    ],
)
def test_what_is_wrong_goes_back_once(garden, change, words):
    task(garden)
    verdicts, model = go(garden, BRIEF | change, BRIEF)
    assert verdicts == {"pond.md": "brief"} and words in model.asked[1]
    verdicts, model = go(garden, BRIEF | change, again=True)
    assert verdicts == {"pond.md": "failed"} and len(model.asked) == 2
    assert keep.load(garden, "pond.md")["start"] == BRIEF["start"]  # the one before stays


def test_an_address_from_the_note_is_fine(garden):
    task(garden, note="Order at https://shop.example/liner.")
    assert (
        faults(BRIEF | {"use": [{"what": "", "text": "https://shop.example/liner"}]}, material(garden), False)
        == []
    )


def test_asked_for_by_the_person_it_is_never_clear(garden):
    task(garden)
    verdicts, model = go(garden, EMPTY, BRIEF, wanted=True)
    assert verdicts == {"pond.md": "brief"} and len(model.asked) == 2


@pytest.mark.parametrize(
    ("note", "due", "date", "quote", "found"),
    [
        ("Must be filed by 31.03.2030.", "", "2030-03-31", "filed by 31.03.2030", True),
        ("Must be filed by 31 March.", "", "2030-03-31", "filed by 31 March", True),
        ("Must be filed by 31.03.2030.", "2030-03-20", "2030-03-31", "filed by 31.03.2030", False),
        ("Must be filed by 31.03.2030.", "", "2030-03-30", "filed by 31.03.2030", False),
        ("Must be filed soon.", "", "2030-03-31", "filed by 31.03.2030", False),
        ("Was due 01.02.2030.", "", "2030-02-01", "due 01.02.2030", False),
    ],
)
def test_a_deadline_needs_its_words(garden, note, due, date, quote, found):
    task(garden, note=note, due=due)
    go(garden, BRIEF | {"deadline": {"date": date, "quote": quote}})
    assert bool(keep.load(garden, "pond.md")["deadline"]) is found


def test_a_task_changed_meanwhile_gets_no_brief(garden):
    task(garden)

    def slow(prompt):
        task(garden, note="Something else.")
        return BRIEF

    assert go(garden, slow)[0] == {"pond.md": "failed"}
    assert keep.load(garden, "pond.md") is None


# a run ------------------------------------------------------------------------------------------


def test_today_is_the_view_of_the_page(garden):
    task(garden)
    task(garden, "late.md", status="open", due="2030-03-01")
    task(garden, "far.md", status="open", due="2030-06-01")
    task(garden, "new.md", status="open", due="2030-03-01", priority="untriaged")
    assert sorted(Run(garden, Model(BRIEF), TODAY).in_today()) == ["late.md", "pond.md"]


def test_without_a_sign_in_the_run_ends_and_says_why(garden):
    for i in range(8):
        task(garden, f"t{i}.md")
    model = Model(engine.Stop("Claude Code is not signed in."))
    with pytest.raises(BriefError, match="not signed in"):
        Run(garden, model, TODAY).go([f"t{i}.md" for i in range(8)])
    assert len(model.asked) <= 4
    assert "not signed in" in job(garden).progress()["problem"]["message"]
    assert job(garden).progress()["running"] is None


def test_one_failure_does_not_stop_the_others(garden):
    task(garden)
    task(garden, "rake.md", title="Rake")

    def some(prompt):
        if "Title: Rake" in prompt:
            raise engine.Failed("No usable answer.")
        return BRIEF

    assert go(garden, some, names=("pond.md", "rake.md"))[0] == {"pond.md": "brief", "rake.md": "failed"}
    said = job(garden).progress()
    assert said["failed"] == {"rake.md": "No usable answer."}
    assert said["result"]["brief"] == 1 and said["result"]["failed"] == 1


def test_only_one_run_at_a_time(garden):
    task(garden)
    with job(garden).only_one(), pytest.raises(BriefError, match="Another run"):
        go(garden)


def test_briefs_of_finished_tasks_go(garden):
    task(garden)
    task(garden, "rake.md")
    go(garden, names=("pond.md", "rake.md"))
    (garden / "tasks" / "rake.md").unlink()
    go(garden)
    assert [p.name for p in (garden / ".bregma" / "briefs").iterdir()] == ["pond.json"]


def test_a_damaged_or_linked_brief_counts_as_none(garden, tmp_path):
    task(garden)
    go(garden)
    path = garden / ".bregma" / "briefs" / "pond.json"
    for text in ("{", "[]", '{"verdict": "brief"}'):
        path.write_text(text)
        assert keep.load(garden, "pond.md") is None
    path.unlink()
    path.symlink_to(tmp_path / "x")
    assert keep.load(garden, "pond.md") is None


@pytest.mark.parametrize("given", [{"model": "--danger"}, {"never": "notes"}, {"projects": ["x"]}, []])
def test_settings_that_cannot_be_used_stop_the_run(garden, given):
    write_settings(garden, {"brief": given or "x"})
    with pytest.raises(BriefError):
        settings.load(garden)


def test_of_two_copies_the_later_brief_stays():
    old, new = (json.dumps({"at": f"2030-03-0{d}T10:00:00+01:00"}).encode() for d in (1, 2))
    assert shared.newer(new, old) and not shared.newer(old, new)


# commands and page ------------------------------------------------------------------------------


@pytest.fixture
def model(monkeypatch):
    made = Model(BRIEF)
    monkeypatch.setattr(engine, "ask", made)
    return made


def test_the_commands(garden, model, capsys):
    task(garden)
    where = ["--folder", str(garden)]
    assert cli.main(["brief", *where, "--dry-run", "today"]) == 0
    assert "reads pond.md" in capsys.readouterr().out and not model.asked
    assert cli.main(["brief", *where, "today"]) == 0
    assert cli.main(["brief", *where, "show", "pond"]) == 0
    assert "Start here: Call Kim" in capsys.readouterr().out
    assert cli.main(["brief", *where, "--json", "list"]) == 0
    assert json.loads(capsys.readouterr().out)["briefs"][0]["verdict"] == "brief"
    assert cli.main(["brief", *where, "nothing"]) == 1


def post(client, path):
    return client.post(path, json={}, headers={"X-Bregma-Token": client.token})


def test_the_page_starts_a_run_and_reads_the_brief(garden, client, monkeypatch):
    task(garden)
    go(garden)
    listed = client.get("/api/v1/briefs").json()
    assert listed["briefs"]["pond.md"]["verdict"] == "brief" and listed["running"] is None
    one = client.get("/api/v1/briefs/pond.md").json()
    assert one["fresh"] and one["brief"]["start"] == BRIEF["start"]
    task(garden, note="New.")
    assert client.get("/api/v1/briefs/pond.md").json()["fresh"] is False
    started = []
    monkeypatch.setattr(
        briefs_api.Starter, "command", lambda s, n: started.append(n) or [sys.executable, "-c", ""]
    )
    assert post(client, "/api/v1/briefs/today").status_code == 200
    assert post(client, "/api/v1/briefs/pond.md").status_code == 200
    assert post(client, "/api/v1/briefs/none.md").status_code == 404
    assert client.get("/api/v1/briefs/none.md").status_code == 404
    assert started == [None, "pond.md"]


def test_the_page_needs_its_token(garden, client):
    task(garden)
    assert client.post("/api/v1/briefs/today", json={}).status_code == 403


def test_the_command_of_the_page_is_fixed(garden):
    command = briefs_api.Starter(garden).command("-x.md")
    assert command[1:4] == ["-m", "bregma", "brief"] and command[-2:] == ["--", "-x.md"]


def test_text_for_agents_names_the_deadline(garden):
    task(garden, note="File it by 31.03.2030.")
    go(garden, BRIEF | {"deadline": {"date": "2030-03-31", "quote": "by 31.03.2030"}})
    assert "deadline: 2030-03-31" in show.text(keep.load(garden, "pond.md"))
    assert dt.date(2030, 3, 31) > TODAY

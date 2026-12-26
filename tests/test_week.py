"""The outcomes of the week: read from a note, one checkbox changed."""

import json

import pytest
from conftest import TODAY, write_settings
from task_helpers import make

from bregma import cli
from bregma.week import Changed, WeekError, plan

# TODAY is Sunday, 10.03.2030, the last day of week 10
FILE = "2030-W10-week.md"
TEXT = """# Week 10

- [ ] Not an outcome

## Outcomes

- [ ] The offer is **decided** (goal: A pond)
  - offer.md
  - [ ] [liner](tasks/liner.md)
- [x] The shed is empty
  - gone.md

Some words.

## Not this week

- [ ] The roof
"""


@pytest.fixture
def noted(garden):
    (garden / "notes").mkdir()
    (garden / "notes" / FILE).write_text(TEXT)
    make(garden, "offer.md", title="Get the offer", status="done", folder="tasks/archive")
    make(garden, "liner.md", title="Ask about the liner")
    return garden


def test_the_outcomes_with_their_tasks(noted):
    found = plan.read(noted, TODAY)
    assert (found["week"], found["file"]) == ("2030-W10", f"notes/{FILE}")
    first, second = found["outcomes"]
    assert (first["text"], first["goal"], first["done"]) == ("The offer is **decided**", "A pond", False)
    assert [(t["name"], t["status"]) for t in first["tasks"]] == [("offer.md", "done"), ("liner.md", "open")]
    assert (second["done"], second["tasks"], second["gone"]) == (True, [], 1)
    assert plan.words(first) == "1 of 2 tasks done" and plan.words(second) == "no tasks yet"


def test_the_words_state_and_do_not_judge():
    def words(*states):
        return plan.words({"tasks": [{"status": s} for s in states]})

    assert words("open", "waiting") == "not started"
    assert words("open", "in-progress") == "started"
    assert words("done") == "1 of 1 task done"


def test_a_dropped_task_no_longer_counts(noted):
    make(noted, "liner.md", title="Ask", status="dropped")
    assert [t["name"] for t in plan.read(noted, TODAY)["outcomes"][0]["tasks"]] == ["offer.md"]


def test_german_and_windows_lines(garden):
    (garden / "notes").mkdir()
    text = "## Ergebnisse\r\n\r\n- [ ] Der Teich ist dicht (Ziel: Teich)\r\n"
    path = garden / "notes" / FILE
    path.write_bytes(text.encode())
    found = plan.read(garden, TODAY)
    one = found["outcomes"][0]
    assert (one["text"], one["goal"]) == ("Der Teich ist dicht", "Teich")
    plan.tick(garden, found["version"], one["line"], one["raw"], True, TODAY)
    assert path.read_bytes() == text.replace("[ ]", "[x]").encode()


def test_only_one_mark_is_changed(noted):
    found = plan.read(noted, TODAY)
    one = found["outcomes"][0]
    after = plan.tick(noted, found["version"], one["line"], one["raw"], True, TODAY)
    assert after["outcomes"][0]["done"]
    assert (noted / "notes" / FILE).read_text() == TEXT.replace("- [ ] The offer", "- [x] The offer")
    with pytest.raises(Changed):
        plan.tick(noted, found["version"], one["line"], one["raw"], False, TODAY)


def test_what_is_no_outcome_cannot_be_ticked(noted):
    found = plan.read(noted, TODAY)
    for line, raw in ((2, "- [ ] Not an outcome"), (17, "- [ ] The roof"), (6, "- [ ] Else"), (99, "")):
        with pytest.raises(WeekError, match="no such outcome"):
            plan.tick(noted, found["version"], line, raw, True, TODAY)
    assert (noted / "notes" / FILE).read_text() == TEXT


def test_without_notes_a_file_or_with_a_link(garden, tmp_path):
    assert plan.read(garden, TODAY) == {
        "week": "2030-W10", "used": False, "file": None, "version": None, "outcomes": [],
    }  # fmt: skip
    (garden / "notes").mkdir()
    assert plan.read(garden, TODAY)["used"] is False
    (garden / "goals.md").write_text("# Goals")
    assert plan.read(garden, TODAY)["used"] is True
    (tmp_path / "secret.md").write_text(TEXT)
    (garden / "notes" / FILE).symlink_to(tmp_path / "secret.md")
    assert plan.read(garden, TODAY)["file"] is None


def test_the_page(noted, client):
    found = client.get("/api/v1/week").json()
    one = found["outcomes"][0]
    body = {"version": found["version"], "line": one["line"], "raw": one["raw"], "done": True}
    send = {"X-Bregma-Token": client.token}
    assert client.post("/api/v1/week/check", json=body).status_code == 403
    assert client.post("/api/v1/week/check", json={**body, "line": "6"}, headers=send).status_code == 422
    assert client.post("/api/v1/week/check", json=body, headers=send).json()["outcomes"][0]["done"]
    again = client.post("/api/v1/week/check", json=body, headers=send)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "changed")


def test_the_command(garden, capsys):
    write_settings(garden, {})
    assert cli.main(["week", str(garden)]) == 0
    assert "no outcomes" in capsys.readouterr().out
    assert cli.main(["week", str(garden), "--last", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["outcomes"] == []


def test_lines_that_only_look_like_outcomes(garden):
    (garden / "notes").mkdir()
    text = (
        "\ufeff## Outcomes\n-\u00a0[ ] Odd space\n```\n- [ ] An example\n```\n"
        "- [ ] Real\n  - Pond offer.md\n  - `liner.md`\n"
    )
    (garden / "notes" / FILE).write_text(text)
    make(garden, "Pond offer.md", title="Offer")
    make(garden, "liner.md", title="Liner")
    found = plan.read(garden, TODAY)
    assert [o["text"] for o in found["outcomes"]] == ["Real"]
    one = found["outcomes"][0]
    assert [t["name"] for t in one["tasks"]] == ["Pond offer.md", "liner.md"] and one["gone"] == 0
    assert plan.tick(garden, found["version"], one["line"], one["raw"], True, TODAY)["outcomes"][0]["done"]

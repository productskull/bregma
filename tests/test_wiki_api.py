"""The calls of the page Wiki, taking changes back, and the commands."""

import io
import json
import sys

import pytest
from wiki_helpers import PLOT, drop, first, page, run, start

from bregma import cli
from bregma.server import wiki_api
from bregma.wiki import feed
from bregma.wiki.place import Place


@pytest.fixture
def place(garden):
    return start(garden)


@pytest.fixture
def send(client, app, monkeypatch):
    started = []
    monkeypatch.setattr(app.state.wiki, "start", lambda: started.append(1))

    def call(path, body):
        headers = {"X-Bregma-Token": client.token}
        return client.post(f"/api/v1/wiki{path}", json=body, headers=headers)

    call.started = started
    return call


def read(client, path):
    answer = client.get(f"/api/v1/wiki{path}")
    assert answer.status_code == 200, answer.text
    return answer.json()


def second(garden):
    drop(garden, "b.md", "---\ndate: 2030-04-02\n---\nWe now have seven frogs and two newts.")
    entries, _ = run(
        garden,
        lambda c: c.page(
            PLOT, ("The pond has 7 frogs.", "have seven frogs"), ("The pond has 2 newts.", "two newts")
        ),
    )
    return entries[0]


def test_the_state(client, garden, place):
    drop(garden, "photo.png", b"x")
    run(garden)
    drop(garden, "a.md", "Words.")
    state = read(client, "")
    assert state["folder"] == {"path": "wiki", "exists": True}
    waiting = {w["name"]: w["failed"] for w in state["waiting"]}
    assert waiting == {"photo.png": True, "a.md": False}
    assert state["running"] is None and state["problem"] is None and state["last"] and state["needs"] == 1


def test_reading_writes_nothing_and_works_without_a_wiki(client, garden):
    assert read(client, "")["folder"]["exists"] is False
    assert read(client, "/feed") == {"entries": [], "more": False}
    assert read(client, "/pages") == {"pages": []}
    assert [p.name for p in garden.iterdir()] == ["tasks"]


def test_writing_without_a_wiki_is_refused(send, garden):
    answer = send("/add", {"text": "Words"})
    assert answer.status_code == 409 and "bregma setup" in answer.json()["error"]["message"]
    assert [p.name for p in garden.iterdir()] == ["tasks"]


def test_pages_search_a_page_and_its_source(client, garden, place):
    entry = first(garden)
    source_id = entry["source"]["id"]
    assert read(client, "/pages")["pages"][0]["as_of"] == "2030-03-01"
    (hit,) = read(client, "/pages?q=FROGS pond")["pages"]
    assert hit["hits"] == ["The pond gets 4 frogs."] and hit["lines"] == 1
    assert read(client, "/pages?q=whale")["pages"] == []
    shown = read(client, f"/page?path={PLOT}")
    assert shown["sections"][0]["lines"] == [{"text": "The pond gets 4 frogs.", "sources": [source_id]}]
    assert shown["sources"][source_id]["from"] == "Kim"
    assert read(client, f"/source?id={source_id}")["text"] == "The pond gets four frogs and 3 fish.\n"
    for path in ("../../tasks/a.md", "index.md", "none.md"):
        assert client.get("/api/v1/wiki/page", params={"path": path}).status_code == 404
    assert client.get("/api/v1/wiki/source?id=../x").status_code == 404


def test_the_feed_in_parts_and_filtered(client, garden, place, monkeypatch):
    first(garden)
    drop(garden, "photo.png", b"x")
    run(garden)
    monkeypatch.setattr(feed, "PAGE_SIZE", 1)
    one = read(client, "/feed")
    assert one["more"] and len(one["entries"]) == 1
    two = read(client, f"/feed?before={one['entries'][0]['id']}")
    assert not two["more"] and two["entries"][0]["id"] != one["entries"][0]["id"]
    assert [e["state"] for e in read(client, "/feed?needs=1")["entries"]] == ["failed"]
    assert [e["state"] for e in read(client, f"/feed?page={PLOT}")["entries"]] == ["done"]


def test_undo_one_change_then_all(send, garden, place):
    first(garden)
    entry = second(garden)
    replaced = next(c["id"] for c in entry["changes"] if c["kind"] == "replaced")
    after = send(f"/feed/{entry['id']}/undo", {"change": replaced}).json()
    assert [c["undone"] for c in after["changes"]].count(True) == 1
    text = page(garden)
    assert "gets 4 frogs" in text and "7 frogs" not in text and "2 newts" in text and "Earlier" not in text
    assert send(f"/feed/{entry['id']}/undo", {"change": replaced}).status_code == 404
    send(f"/feed/{entry['id']}/undo", {"change": None})
    assert "newts" not in page(garden) and "gets 4 frogs" in page(garden)
    run(garden)
    assert len(feed.every(place)) == 2  # not taken for an edit by hand


def test_undo_after_the_page_moved_on(send, garden, place):
    old = first(garden)
    new = second(garden)
    answer = send(f"/feed/{old['id']}/undo", {"change": None})
    assert answer.status_code == 409 and answer.json()["error"]["code"] == "changed"
    send(f"/feed/{new['id']}/undo", {"change": None})
    assert send(f"/feed/{old['id']}/undo", {"change": None}).status_code == 200
    assert not (garden / "wiki" / PLOT).exists()


def test_adding_text(send, garden, place):
    given = {"text": "# Pond news\nWords", "title": "", "from": "Kim: the\nboss", "date": "soon", "link": ""}
    assert send("/add", given).json()["waiting"] == [{"name": "pond-news.md", "failed": False}]
    text = (garden / "inbox/pond-news.md").read_text()
    assert text == '---\nfrom: "Kim: the boss"\n---\n\n# Pond news\nWords\n'
    send("/add", {"text": "Other", "title": "../Pond news"})
    assert {p.name for p in (garden / "inbox").iterdir()} == {"pond-news.md", "pond-news-2.md"}
    assert send("/add", {"text": "  "}).status_code == 422
    assert send("/add", {"text": "x", "kind": "correction"}).status_code == 422
    assert send.started == []


def test_correcting_starts_a_run(send, garden, place):
    first(garden)
    body = {"text": "Six frogs", "page": PLOT, "line": "The pond gets 4 frogs."}
    assert send("/correct", body).json()["waiting"][0]["name"] == "Correction"
    assert send.started == [1]
    assert send("/correct", {**body, "page": "../x.md"}).status_code == 404


def test_settling_places_and_trying_again(send, garden, place):
    (garden / "where-to-look.md").write_text(
        "# Places\n\n| A | B | C | D | E |\n|---|---|---|---|---|\n\nMine.\n"
    )
    drop(garden, "a.md", "Prices are at https://p.example now")
    one = {"name": "Prices | list", "link": "https://p.example", "answers": "Cost", "in_charge_of": "Prices"}
    more = {"places": [one, {**one, "name": "No"}], "conflicts": [{"page": "", "text": "Which?"}]}
    entry = run(garden, lambda c: more)[0][0]
    where = f"/feed/{entry['id']}"
    assert send(f"{where}/settle", {"conflict": 0}).json()["conflicts"][0]["settled"]
    assert send(f"{where}/settle", {"conflict": 4}).status_code == 404
    assert send(f"{where}/place", {"place": 0, "take": True}).json()["places"][0]["state"] == "accepted"
    send(f"{where}/place", {"place": 0, "take": True})
    send(f"{where}/place", {"place": 1, "take": False})
    text = (garden / "where-to-look.md").read_text()
    assert text.count("Prices / list") == 1 and "| No |" not in text
    assert text.endswith("| Prices / list | https://p.example | Cost | Prices |  |\n\nMine.\n")
    assert send(f"{where}/again", {}).status_code == 409
    drop(garden, "photo.png", b"x")
    failed = run(garden)[0][0]
    assert send(f"/feed/{failed['id']}/again", {}).status_code == 200 and send.started == [1]
    assert send("/feed/..%2F..%2Fworkspace/undo", {"change": None}).status_code == 404


def test_deciding_a_line_that_is_no_longer_in_the_document(send, client, garden, place):
    block = "---\nlink: https://docs.example/d/pond\n---\n"
    drop(garden, "a.md", block + "The pond gets four frogs.")
    run(garden, lambda c: c.page(PLOT, ("The pond gets 4 frogs.", "gets four frogs")))
    drop(garden, "b.md", block + "Nothing about frogs.")
    entry = run(garden)[0][0]
    assert read(client, "")["needs"] == 1
    where = f"/feed/{entry['id']}/gone"
    assert client.post(f"/api/v1/wiki{where}", json={"gone": 0, "keep": True}).status_code == 403
    for body in ({"gone": 0}, {"gone": True, "keep": True}, {"gone": 0, "keep": 1}):
        assert send(where, body).status_code == 422
    assert send(where, {"gone": 3, "keep": True}).status_code == 404
    assert send(where, {"keep": False, "gone": 0}).json()["gone"][0]["state"] == "out"
    assert "## Earlier" in page(garden) and read(client, "")["needs"] == 0


def test_the_command_is_fixed_and_the_answer_shows_the_run(garden, place, app, monkeypatch):
    assert app.state.wiki.command() == [sys.executable, "-m", "bregma", "wiki", "run", str(garden)]
    code = (
        "import sys, time; from pathlib import Path; from bregma.wiki.place import Place\n"
        "with Place(Path(sys.argv[1])).only_one(): time.sleep(1.5)"
    )
    monkeypatch.setattr(wiki_api.Starter, "command", lambda s: [sys.executable, "-c", code, str(s.root)])
    drop(garden, "a.md", "Words")
    app.state.wiki.start()
    from bregma.wiki import show

    assert show.state(Place(garden))["running"]["name"] == "a.md"


def test_the_commands(garden, place, capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "stdin", io.StringIO("Some words"))
    assert cli.main(["wiki", "add", str(garden), "--title", "Pond"]) == 0
    (tmp_path / "x.txt").write_text("---\ntitle: Old\n---\nText")
    assert cli.main(["wiki", "add", str(garden), str(tmp_path / "x.txt"), "--from", "Kim"]) == 0
    assert {p.name for p in (garden / "inbox").iterdir()} == {"pond.md", "old.md"}
    for path in (garden / "inbox").iterdir():
        path.unlink()
    entry = first(garden)
    assert cli.main(["wiki", "feed", str(garden)]) == 0
    assert "+ projects/pond.md: The pond gets 4 frogs." in capsys.readouterr().out
    assert cli.main(["wiki", "undo", str(garden), entry["id"], "1"]) == 0
    assert "(undone)" in capsys.readouterr().out and not (garden / "wiki" / PLOT).exists()
    assert cli.main(["wiki", "run", str(garden)]) == 0
    assert "Nothing to process." in capsys.readouterr().out
    assert cli.main(["wiki", "undo", str(garden), "nonsense"]) == 1


def test_a_damaged_entry_does_not_hide_the_others(client, garden, place):
    entry = first(garden)
    (place.feed / "20310101T000000000-s-00000000.json").write_text("{")
    assert [e["id"] for e in read(client, "/feed")["entries"]] == [entry["id"]]
    assert json.loads((place.feed / f"{entry['id']}.json").read_text()) == entry

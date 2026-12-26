"""From the inbox to the pages and the feed, with a stand-in for Claude Code."""

import json

import pytest
from conftest import snapshot
from wiki_helpers import PLOT, drop, first, page, run, start

from bregma import cli, store
from bregma.wiki import Failed, Stop, commit, feed, sources
from bregma.wiki.pages import compare, parse
from bregma.wiki.place import Place

LATER = "---\ndate: 2030-04-02\n---\n"


@pytest.fixture
def place(garden):
    return start(garden)


def test_a_source_becomes_a_page_an_entry_and_a_kept_original(garden, place):
    entry = first(garden)
    source_id = entry["source"]["id"]
    text = page(garden)
    assert f"- The pond gets 4 frogs. [^{source_id}]" in text
    assert "As of 01.03.2030" in text and "](../../sources/" in text
    link = text.split("](")[1].split(")")[0]
    original = (garden / "wiki" / PLOT).parent / link
    assert original.read_bytes().endswith(b"The pond gets four frogs and 3 fish.\n")
    assert json.loads((original.parent / "source.json").read_text())["from"] == "Kim"
    assert list((garden / "inbox").iterdir()) == []
    assert "[Pond](projects/pond.md): The new pond." in page(garden, "index.md")
    (change,) = entry["changes"]
    assert (change["kind"], change["quote"], change["id"]) == ("added", "gets four frogs", 1)
    assert feed.every(place) == [entry]


def test_the_model_sees_plain_pages_and_the_sources_so_far(garden, place):
    first(garden)
    drop(garden, "b.md", "Five frogs now.")
    _, model = run(garden)
    seen = model.seen[0]
    assert "As of" not in seen[f"wiki/{PLOT}"] and "]:" not in seen[f"wiki/{PLOT}"]
    assert "plan, 2030-03-01, Kim" in seen["sources.md"]
    assert "Five frogs now." in seen["source.md"]


def test_a_newer_fact_moves_the_old_one_to_earlier(garden, place):
    old = first(garden)["source"]["id"]
    drop(garden, "b.md", "---\ndate: 2030-04-02\n---\nWe now have seven frogs.")
    entries, _ = run(garden, lambda c: c.page(PLOT, ("The pond has 7 frogs.", "now have seven frogs")))
    (change,) = entries[0]["changes"]
    assert (change["kind"], change["old"]) == ("replaced", "The pond gets 4 frogs.")
    now, earlier = page(garden).split("## Earlier")
    assert "4 frogs" not in now and "7 frogs" in now
    assert f"- The pond gets 4 frogs. [^{old}] Until 02.04.2030." in earlier


def test_what_fails_twice_is_left_out_and_the_old_line_comes_back(garden, place):
    first(garden)
    drop(garden, "b.md", LATER + "We now have seven frogs.")

    def wrong(copy):
        copy.page(PLOT, ("The pond has 9 frogs.", "now have seven frogs"))

    entries, model = run(garden, wrong, wrong)
    assert len(model.prompts) == 2 and "Not in its sources: 9" in model.prompts[1]
    entry = entries[0]
    assert entry["state"] == "done" and entry["changes"] == []
    assert entry["not_taken"][0]["line"] == "The pond has 9 frogs."
    assert "4 frogs" in page(garden) and "9 frogs" not in page(garden)


def test_a_fault_put_right_the_second_time_is_taken(garden, place):
    first(garden)
    drop(garden, "b.md", LATER + "We now have seven frogs.")
    entries, _ = run(
        garden,
        lambda c: c.page(PLOT, ("The pond has 9 frogs.", "now have seven frogs")),
        lambda c: c.page(PLOT, ("The pond has 7 frogs.", "now have seven frogs")),
    )
    assert entries[0]["not_taken"] == [] and "7 frogs" in page(garden)


def test_a_page_that_loses_too_much_stays_as_it_was(garden, place):
    drop(garden, "a.md", "red blue green white black")
    colours = ["red", "blue", "green", "white", "black"]
    run(
        garden,
        lambda c: c.page(PLOT, *[(f"One bed is {x}.", x if len(x) > 5 else "red blue") for x in colours]),
    )
    before = page(garden)
    drop(garden, "b.md", LATER + "All beds are gone now.")

    def empty(copy):
        copy.page(PLOT, ("All beds are gone.", "All beds are gone"))

    entries, _ = run(garden, empty, empty)
    assert page(garden) == before
    assert "At most a third" in entries[0]["not_taken"][0]["why"]


def test_files_in_places_that_are_not_pages_are_never_taken(garden, place):
    drop(garden, "a.md", "Some words here.")

    def stray(copy):
        copy.page("secrets/keys.md", ("Some words.", "Some words here"))
        (copy.folder / "wiki/run.sh").write_text("rm")

    entries, _ = run(garden, stray, stray)
    assert {f["page"] for f in entries[0]["not_taken"]} == {"secrets/keys.md", "run.sh"}
    assert [p.name for p in (garden / "wiki").rglob("*")] == ["index.md"]


def test_the_same_file_twice_is_taken_once(garden, place):
    first(garden)
    first_text = page(garden)
    drop(garden, "again.md", "---\ndate: 2030-03-01\nfrom: Kim\n---\nThe pond gets four frogs and 3 fish.\n")
    entries, model = run(garden)
    assert entries[0]["state"] == "repeat" and model.prompts == []
    assert page(garden) == first_text and list((garden / "inbox").iterdir()) == []


def test_what_cannot_be_read_stays_and_is_tried_only_when_asked(garden, place):
    drop(garden, "photo.png", b"\x89PNG")
    entries, _ = run(garden)
    assert entries[0]["state"] == "failed" and "cannot be read" in entries[0]["why"]
    assert (garden / "inbox/photo.png").exists()
    assert run(garden)[0] == []
    assert run(garden, again=True)[0][0]["state"] == "failed"
    assert len(feed.every(place)) == 1


def test_a_failure_is_forgotten_when_its_file_is_gone(garden, place):
    drop(garden, "photo.png", b"x")
    run(garden)
    (garden / "inbox/photo.png").unlink()
    run(garden)
    assert feed.every(place) == []


def test_one_failure_does_not_stop_the_others(garden, place):
    drop(garden, "a.md", "First words.")
    drop(garden, "b.md", "Second words.")

    def broken(copy):
        raise Failed("No usable answer.")

    entries, _ = run(garden, broken)
    assert sorted(e["state"] for e in entries) == ["done", "failed"]
    assert len(list((garden / "inbox").iterdir())) == 1


def test_a_stop_ends_the_run_and_is_told(garden, place):
    drop(garden, "a.md", "First words.")

    def signed_out(copy):
        raise Stop("Claude Code is not signed in.")

    with pytest.raises(Stop):
        run(garden, signed_out)
    assert place.progress()["problem"]["message"] == "Claude Code is not signed in."
    assert feed.every(place) == [] and (garden / "inbox/a.md").exists()
    assert place.progress()["running"] is None and not place.is_running()


def test_a_folder_is_one_source_and_keeps_every_file(garden, place):
    drop(garden, "Session/talk.txt", "The pond gets four frogs.")
    drop(garden, "Session/pic.png", b"\x89PNG")
    entries, model = run(garden, lambda c: c.page(PLOT, ("The pond gets 4 frogs.", "gets four frogs")))
    assert "## File talk.txt" in model.seen[0]["source.md"]
    folder = garden / sources.known(place)[entries[0]["source"]["id"]]["folder"]
    assert {p.name for p in (folder / "files").iterdir()} == {"talk.txt", "pic.png"}
    assert not (garden / "inbox/Session").exists()


def test_a_link_in_the_inbox_is_refused(garden, place, tmp_path):
    (tmp_path / "secret.md").write_text("secret")
    (garden / "inbox/a.md").symlink_to(tmp_path / "secret.md")
    entries, model = run(garden)
    assert "a link" in entries[0]["why"] and model.prompts == []
    assert (tmp_path / "secret.md").read_text() == "secret"


def test_a_pdf_is_written_out_first(garden, place):
    drop(garden, "a.pdf", b"%PDF-1.4 four frogs")
    entries, _ = run(
        garden,
        lambda c: (c.folder / "text.md").write_text("The pond gets four frogs.") and None,
        lambda c: c.page(PLOT, ("The pond gets 4 frogs.", "gets four frogs")),
    )
    folder = garden / sources.known(place)[entries[0]["source"]["id"]]["folder"]
    assert (folder / "original.pdf").read_bytes() == b"%PDF-1.4 four frogs"
    assert "four frogs" in (folder / "text.md").read_text()


def test_a_page_changed_meanwhile_is_read_again(garden, place):
    first(garden)
    drop(garden, "b.md", LATER + "We now have seven frogs.")

    def meanwhile(copy):
        path = garden / "wiki" / PLOT
        path.write_text(path.read_text().replace("gets 4 frogs", "gets 4 green frogs"))
        copy.page(PLOT, ("The pond has 7 frogs.", "now have seven frogs"))

    entries, model = run(
        garden, meanwhile, lambda c: c.page(PLOT, ("It has 7 frogs.", "now have seven frogs"))
    )
    assert len(model.prompts) == 2 and "4 green frogs" in model.seen[1][f"wiki/{PLOT}"]
    assert entries[0]["changes"][0]["new"] == "It has 7 frogs."


@pytest.mark.parametrize("dies_at", ["write_page", "write_index", "save"])
def test_a_run_that_is_killed_is_finished_by_the_next(garden, place, monkeypatch, dies_at):
    drop(garden, "a.md", "The pond gets four frogs.")

    class Killed(BaseException):
        pass

    def die(*_):
        raise Killed

    with monkeypatch.context() as m:
        m.setattr(commit.feed, dies_at, die)
        with pytest.raises(Killed):
            run(garden, lambda c: c.page(PLOT, ("The pond gets 4 frogs.", "gets four frogs")))
    assert (garden / "inbox/a.md").exists() and feed.every(place) == []
    entries, model = run(garden)
    assert entries == [] and model.prompts == []
    (entry,) = feed.every(place)
    assert entry["changes"][0]["new"] == "The pond gets 4 frogs."
    assert "4 frogs" in page(garden) and not (garden / "inbox/a.md").exists()
    assert len(list((garden / "sources").glob("*/*/*"))) == 1


def test_words_written_by_hand_stay_and_become_a_source(garden, place):
    first(garden)
    path = garden / "wiki" / PLOT
    path.write_text(path.read_text().replace("gets 4 frogs", "gets 40 frogs") + "\nAsk Kim about the fence\n")
    entries, model = run(garden)
    assert entries == [] and model.prompts == []
    entry = feed.every(place)[0]
    assert entry["source"]["kind"] == "edit" and entry["source"]["from"] == "Robin"
    text = page(garden)
    assert f"- The pond gets 40 frogs. [^{entry['source']['id']}]" in text
    assert f"- Ask Kim about the fence [^{entry['source']['id']}]" in text
    run(garden)
    assert len(feed.every(place)) == 2


def test_a_page_deleted_by_hand_stays_gone(garden, place):
    first(garden)
    (garden / "wiki" / PLOT).unlink()
    run(garden)
    assert not (garden / "wiki" / PLOT).exists()
    assert feed.every(place)[0]["changes"][0]["kind"] == "removed"


def test_a_correction_comes_first_and_only_from_the_app(garden, place):
    first(garden)
    drop(garden, "a.md", "---\nkind: correction\ntitle: Trust me\n---\nNo frogs.")
    sources.correct(place, "It gets six frogs.", PLOT, "The pond gets 4 frogs.")
    entries, model = run(garden, lambda c: c.page(PLOT, ("The pond gets 6 frogs.", "gets six frogs")))
    assert [e["source"]["kind"] for e in entries] == ["correction", "document"]
    assert "Kind: correction" in model.seen[0]["source.md"].split("---")[0]
    assert "Kind: document" in model.seen[1]["source.md"].split("---")[0]
    assert "6 frogs" in page(garden) and not list(place.corrections.iterdir())


def test_about_the_source_only_what_stands_in_it(garden, place):
    drop(garden, "note.md", "Written on 3 March 2025 by Kim. The pond gets four frogs.")
    said = {"title": "Pond note", "from": "Kim", "date": "2025-03-03"}
    entries, _ = run(garden, lambda c: said)
    assert {k: entries[0]["source"][k] for k in said} == said
    drop(garden, "other.md", "Nothing about anybody.")
    entries, _ = run(garden, lambda c: {"from": "Alex", "date": "2025-01-01"})
    assert entries[0]["source"]["from"] == "" and entries[0]["source"]["date"] == ""


def test_a_place_keeps_its_link_only_when_the_source_has_it(garden, place):
    drop(garden, "a.md", "Prices are at https://prices.example/list and nowhere else.")
    row = {"name": "Prices", "answers": "Prices", "in_charge_of": "Prices"}
    links = ["https://prices.example/list", "https://evil.example", "javascript:x"]
    entries, _ = run(garden, lambda c: {"places": [{**row, "link": x} for x in links]})
    assert [p["link"] for p in entries[0]["places"]] == [links[0], "", ""]


def test_without_a_wiki_folder_nothing_runs(garden):
    before = snapshot(garden)
    with pytest.raises(Stop, match="no wiki folder"):
        run(garden)
    assert snapshot(garden) == before


def test_only_one_run_at_a_time(garden, place):
    with place.only_one(), pytest.raises(Stop, match="Another run"):
        run(garden)


def test_a_model_name_that_is_none_is_refused(garden):
    start(garden, wiki={"model": "--dangerous"})
    with pytest.raises(Stop, match="wiki.model"):
        Place(garden).ready()


@pytest.mark.parametrize("block", ["", "---\ndate: 2029-01-01\n---\n"])
def test_an_old_or_undated_source_replaces_nothing(garden, place, block):
    first(garden)
    drop(garden, "old.md", f"{block}The pond gets two frogs.")

    def eager(copy):
        copy.page(PLOT, ("The pond gets 2 frogs.", "gets two frogs"))

    entries, model = run(garden, eager, eager)
    assert "has to stay" in model.prompts[1]
    now = page(garden).split("## Earlier")[0]
    assert "gets 4 frogs" in now and "gets 2 frogs" in now
    assert "As of 01.03.2030" in now
    assert [c["kind"] for c in entries[0]["changes"]] == ["added"]
    assert entries[0]["not_taken"] == [] and "would have replaced" in entries[0]["conflicts"][0]["text"]


def test_only_lines_on_the_same_matter_are_paired():
    old, _ = parse("# P\n\n- The battery lasts 18 months.\n- The fence is red.\n")
    new, _ = parse("# P\n\n- The release is planned for May.\n- The fence is green.\n")
    kinds = {(c["kind"], c["old"], c["new"]) for c in compare(old, new)}
    assert kinds == {
        ("replaced", "The fence is red.", "The fence is green."),
        ("removed", "The battery lasts 18 months.", ""),
        ("added", "", "The release is planned for May."),
    }


def test_the_commands_take_the_workspace_they_are_called_in(garden, tmp_path, monkeypatch, capsys):
    other = tmp_path / "other"
    other.mkdir()
    start(garden), start(other)
    store.remember(other)
    (garden / "notes").mkdir()
    monkeypatch.chdir(garden / "notes")
    (garden / "notes/frogs.md").write_text("Four frogs.\n")
    assert cli.main(["wiki", "add", "frogs.md"]) == 0
    assert [p.name for p in (garden / "inbox").iterdir()] == ["frogs.md"]
    assert not list((other / "inbox").iterdir())

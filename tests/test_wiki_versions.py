"""A document that comes in again after it changed, and me.md."""

import pytest
from wiki_helpers import PLOT, drop, page, run, start

from bregma.wiki import Changed, Missing, feed, sources

LINK = "https://docs.example/d/pond"
FROGS, NEWTS = "The pond gets 4 frogs.", "The pond has 2 newts."


@pytest.fixture
def place(garden):
    return start(garden)


def version(garden, text, *steps, date="", link=LINK, name="plan.md"):
    block = f"---\nlink: {link}\n" + (f"date: {date}\n" if date else "") + "---\n"
    drop(garden, name, block + text)
    entries, model = run(garden, *steps)
    return entries[0], model


def original(garden, date="2030-03-01"):
    def step(copy):
        copy.page(PLOT, (FROGS, "gets four frogs"), (NEWTS, "two newts"))

    return version(garden, "The pond gets four frogs and two newts.", step, date=date)[0]


def old_line(line, entry):
    return f"{line} [^{entry['source']['id']}]"


@pytest.mark.parametrize(
    "link",
    [
        "https://docs.example/d/pond",
        "HTTPS://Docs.Example/d/pond/edit?tab=t.1#h",
        "https://docs.example/d/pond/view/",
        "https://docs.example/d/pond/preview?usp=x",
        "https://docs.example/d/pond/copy",
    ],
)
def test_links_of_one_document_compare_equal(link):
    assert sources.link_key(link) == LINK


def test_what_is_no_web_link_does_not_count():
    assert not any(map(sources.link_key, ["", "file:///a", "javascript:x", "https://", "https://[x"]))
    assert sources.link_key("https://docs.example/d/Pond") != LINK


def test_a_next_version_gets_the_text_of_the_last_one(garden, place):
    first = original(garden)
    _, model = version(garden, "Other words.", link=f"{LINK}/edit?tab=t.0")
    assert "two newts" in model.seen[0]["before.md"]
    assert f"earlier versions are: {first['source']['id']}" in model.prompts[0]
    _, model = version(garden, "Elsewhere.", link="https://docs.example/d/fence")
    assert "before.md" not in model.seen[0] and "new version of a document." not in model.prompts[0]


def test_an_undated_next_version_replaces_its_own_line(garden, place):
    first = original(garden)

    def step(copy):
        copy.page(PLOT, ("The pond has 7 frogs.", "have seven frogs"), old_line(NEWTS, first))

    entry, model = version(garden, "We now have seven frogs and two newts.", step)
    assert len(model.prompts) == 1
    assert [(c["kind"], c["old"]) for c in entry["changes"]] == [("replaced", FROGS)]
    assert entry["gone"] == [] and entry["conflicts"] == []


def test_but_not_a_line_that_rests_on_another_source_too(garden, place):
    first = original(garden)
    drop(garden, "kim.md", "---\ndate: 2030-03-05\n---\nIt gets four frogs.")

    def confirm(copy):
        copy.page(PLOT, f"{old_line(FROGS, first)}[^{copy.id}]", old_line(NEWTS, first))

    run(garden, confirm)

    def eager(copy):
        copy.page(PLOT, ("The pond has 7 frogs.", "have seven frogs"), old_line(NEWTS, first))

    _, model = version(garden, "We now have seven frogs and two newts.", eager, eager)
    assert "has to stay" in model.prompts[1]
    assert "gets 4 frogs" in page(garden).split("## Earlier")[0]


def test_an_earlier_dated_version_is_not_a_next_one(garden, place):
    original(garden)
    _, model = version(garden, "The pond gets two frogs.", date="2030-02-01")
    assert "before.md" not in model.seen[0]
    assert feed.every(place)[0]["gone"] == []


def test_a_dropped_line_is_asked_about_and_a_said_one_is_confirmed(garden, place):
    first = original(garden)
    entry, _ = version(garden, "The pond gets four frogs, nothing else.")
    new = entry["source"]["id"]
    assert entry["changes"] == []
    assert entry["gone"] == [{"page": PLOT, "line": NEWTS, "quote": "two newts", "state": "open"}]
    assert feed.needs(entry) == 1
    assert f"- {FROGS} [^{first['source']['id']}][^{new}]" in page(garden)
    assert f"- {NEWTS} [^{first['source']['id']}]\n" in page(garden)
    run(garden)
    assert len(feed.every(place)) == 2  # not taken for an edit by hand


def test_a_quote_stands_only_as_whole_words(garden, place):
    original(garden)
    entry, _ = version(garden, "The pond gets four frogspawn and two newtses.")
    assert [g["line"] for g in entry["gone"]] == [FROGS, NEWTS]


def test_a_line_the_model_takes_out_comes_back_and_is_asked(garden, place):
    first = original(garden)
    before = page(garden).split("## Status")[1].split("[^")[0]

    def forget(copy):
        copy.page(PLOT, old_line(NEWTS, first))

    entry, model = version(garden, "Nothing about them.", forget)
    assert len(model.prompts) == 1 and entry["changes"] == []
    assert [g["line"] for g in entry["gone"]] == [FROGS, NEWTS]
    now = page(garden)
    assert "Earlier" not in now and now.split("## Status")[1].split("[^")[0] == before


def test_keep_is_remembered_at_the_third_version(garden, place):
    original(garden)
    entry, _ = version(garden, "The pond gets four frogs.")
    before = page(garden)
    assert feed.decide_gone(place, entry["id"], 0, True)["gone"][0]["state"] == "kept"
    assert page(garden) == before
    assert feed.decide_gone(place, entry["id"], 0, False)["gone"][0]["state"] == "kept"
    third, _ = version(garden, "Still four frogs: the pond gets four frogs.")
    assert third["gone"] == []


def test_take_out_moves_the_line_to_earlier(garden, place):
    first = original(garden)
    entry, _ = version(garden, "The pond gets four frogs.", date="2030-04-02")
    after = feed.decide_gone(place, entry["id"], 0, False)
    assert after["gone"][0]["state"] == "out" and feed.needs(after) == 0
    now, earlier = page(garden).split("## Earlier")
    assert "newts" not in now
    assert f"- {NEWTS} [^{first['source']['id']}] Until 02.04.2030." in earlier
    assert feed.decide_gone(place, entry["id"], 0, False) == after
    run(garden)
    assert len(feed.every(place)) == 2
    with pytest.raises(Missing):
        feed.decide_gone(place, entry["id"], 1, True)


def test_a_line_that_is_already_gone_is_said(garden, place):
    original(garden)
    entry, _ = version(garden, "The pond gets four frogs.")
    path = garden / "wiki" / PLOT
    path.write_text(path.read_text().replace("2 newts", "3 newts"))
    with pytest.raises(Changed, match="not on the page"):
        feed.decide_gone(place, entry["id"], 0, False)
    assert feed.get(place, entry["id"])["gone"][0]["state"] == "open"


def test_an_entry_from_before_still_works(garden, place):
    entry = original(garden)
    del entry["gone"]
    feed.save(place, entry)
    assert feed.needs(entry) == 0
    version(garden, "The pond gets four frogs.")
    with pytest.raises(Missing):
        feed.decide_gone(place, entry["id"], 0, True)


def test_me_md_is_given_to_the_model(garden, place):
    (garden / "me.md").write_text("Robin, also written Robyn.\n" + "x" * 30_000)
    drop(garden, "a.md", "Words.")
    _, model = run(garden)
    assert model.seen[0]["me.md"].startswith("Robin, also") and len(model.seen[0]["me.md"]) == 20_000
    assert "The wiki is for Robin." in model.prompts[0]


def test_a_link_as_me_md_is_left_alone(garden, tmp_path):
    start(garden, person="")
    (tmp_path / "secret.md").write_text("secret")
    (garden / "me.md").symlink_to(tmp_path / "secret.md")
    drop(garden, "a.md", "Words.")
    _, model = run(garden)
    assert "me.md" not in model.seen[0] and "The wiki is for" not in model.prompts[0]

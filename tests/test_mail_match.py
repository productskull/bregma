"""Finding the task a later mail is about."""

import pytest
from mail_fixtures import Garden, match_answer, read_answer

from bregma.jobs.mail.match import alike


@pytest.fixture
def garden(tmp_path, monkeypatch):
    monkeypatch.setenv("BREGMA_STATE_DIR", str(tmp_path / "state"))
    return Garden(tmp_path / "garden")


def test_mails_of_one_run_find_each_other(garden):
    first = garden.mail("Hedge delivery")
    garden.mail("Re: Hedge delivery", "It comes a day later.", in_reply_to=first)
    run, client = garden.run(
        read_answer(title="Receive the hedge"),
        read_answer(title="Note the new day", summary="One day later."),
        match_answer("news", 1),
    )
    assert len(garden.names()) == 1
    assert run.out["news"][0]["filename"] == garden.names()[0]
    note = garden.store().get(garden.names()[0]).note
    assert "07.12.2026 (from " in note and "One day later." in note
    assert "Task 1:" in client.calls[2]["messages"][0]["content"]


@pytest.mark.parametrize(
    "subject, sender",
    [
        ("AW: Hedge delivery", "other@example.org"),
        ("Hedge delivery", "Nursery <billing@example.org>"),
    ],
)
def test_thread_without_ids_and_repeats(garden, subject, sender):
    garden.mail("Hedge delivery")
    garden.run(read_answer(title="Receive the hedge"))
    garden.mail(subject, **{"from": sender})
    run, _ = garden.run(read_answer(title="Something else entirely"), match_answer("same", 1))
    assert run.out["same"] == 1 and len(garden.names()) == 1


def test_news_on_a_finished_task_makes_a_new_one(garden):
    garden.mail("Hedge delivery")
    garden.run(read_answer(title="Receive the hedge"))
    old = garden.store().open()[0]
    garden.store().change(old.name, old.version, set={"status": "done"})
    garden.mail("Re: Hedge delivery", "One plant is broken, please answer.")
    garden.run(read_answer(title="Claim the broken plant"), match_answer("news", 1))
    new = garden.store().open()[0]
    assert old.name in garden.store().get(new.name).note
    assert garden.decisions()[-1]["reason"] == f"follows {old.name}"


def test_information_never_makes_a_task(garden):
    garden.task("hedge.md", title="Receive the hedge plants")
    garden.mail("Parcel")
    garden.run(read_answer(kind="info", title="Receive hedge plants today"), match_answer("new"))
    assert garden.names() == ["hedge.md"] and garden.decisions()[0]["outcome"] == "info"


def test_a_choice_that_is_not_there_fails(garden):
    garden.task("hedge.md", title="Receive the hedge plants")
    garden.mail()
    run, _ = garden.run(read_answer(title="Receive hedge plants"), match_answer("same", 4))
    assert run.out["failed"] == 1 and garden.decisions()[0]["tokens"]["in"] == 200


def test_at_most_five_candidates(garden):
    for number in range(8):
        garden.task(f"h{number}.md", title="Receive the hedge plants")
    garden.mail()
    garden.run(read_answer(title="Receive hedge plants"), match_answer("new"))
    assert len(garden.decisions()[0]["candidates"]) == 5


def test_a_file_that_cannot_be_changed_gets_a_task_beside_it(garden):
    broken = garden.root / "tasks/receive-hedge-plants.md"
    broken.write_text("---\ntitle: Receive the hedge plants\n")
    garden.mail()
    garden.run(read_answer(title="Receive the hedge plants"), match_answer("news", 1))
    assert [d["outcome"] for d in garden.decisions()] == ["task"]
    assert broken.read_text() == "---\ntitle: Receive the hedge plants\n"


def test_titles_alike():
    assert alike("Pay the invoice of the nursery", "Nursery invoice")
    assert not alike("Pay the invoice", "Pay the fee")

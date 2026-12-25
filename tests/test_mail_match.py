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
    reply = subject.startswith("AW")
    assert (run.out["same"], len(run.out["news"])) == ((0, 1) if reply else (1, 0))
    assert len(garden.names()) == 1


def test_two_letters_with_like_titles_are_never_the_same(garden):
    garden.mail("Letter about the fair")
    garden.mail("Letter about the holidays")
    run, _ = garden.run(
        read_answer(title="Read the letter of the garden school"),
        read_answer(title="Read the letter of the garden school"),
        match_answer("same", 1),
    )
    assert run.out["same"] == 0 and len(garden.names()) == 2


def test_a_reference_number_that_is_new_is_not_dropped(garden):
    garden.mail("Hedge delivery")
    garden.run(read_answer(title="Receive the hedge"))
    garden.mail("Hedge delivery", "Invoice R-118 is attached.")
    run, _ = garden.run(read_answer(title="Pay the hedge", references=["R-118"]), match_answer("same", 1))
    assert len(run.out["news"]) == 1
    assert garden.decisions()[-1]["outcome"] == "news"


def test_a_step_of_its_own_names_the_task_it_belongs_to(garden):
    garden.mail("Hedge delivery")
    garden.run(read_answer(title="Receive the hedge"))
    first = garden.names()[0]
    garden.mail("Hedge delivery", "Please pay.", attachment_names=["invoice-118.pdf"])
    _, client = garden.run(read_answer(title="Pay invoice 118"), match_answer("new", 1))
    new = next(n for n in garden.names() if n != first)
    assert f"Belongs to the task {first}" in garden.store().get(new).note
    assert "Attachments: invoice-118.pdf" in client.calls[0]["messages"][0]["content"]


def test_a_reminder_with_its_day_in_the_subject_finds_the_first_one(garden):
    garden.mail("Books are due (notice of 05.12.2026)")
    garden.mail("Books are due (notice of 07.12.2026)")
    run, _ = garden.run(
        read_answer(title="Return books"), read_answer(title="Bring back"), match_answer("same", 1)
    )
    assert run.out["same"] == 1 and len(garden.names()) == 1


def test_an_attached_invoice_is_always_a_task_of_its_own(garden):
    garden.mail("Hedge delivery")
    garden.run(read_answer(title="Receive the hedge"))
    garden.mail("Hedge delivery", "Your invoice is attached.", attachment_names=["Rechnung_118.pdf"])
    _, client = garden.run(read_answer(kind="info", title="File invoice 118"), match_answer("news", 1))
    assert client.calls[0]["messages"][0]["content"].endswith("check and pay it.")
    assert garden.decisions()[-1]["outcome"] == "task"
    garden.mail("Water", "Der Betrag wird per Lastschrift eingezogen.", attachment_names=["Rechnung_9.pdf"])
    garden.run(read_answer(kind="info", title="Water invoice"))
    assert garden.decisions()[-1]["outcome"] == "info"


def test_a_reply_is_never_a_repeat(garden):
    first = garden.mail("Hedge delivery")
    garden.run(read_answer(title="Receive the hedge"))
    garden.mail("AW: Hedge delivery", "Does Friday suit you?", in_reply_to=first)
    garden.run(read_answer(title="Answer about Friday"), match_answer("same", 1))
    assert garden.decisions()[-1]["outcome"] == "news"


def test_an_action_on_a_finished_task_comes_back(garden):
    garden.mail("Portal: new tasks")
    garden.run(read_answer(title="Check the portal"))
    done = garden.store().open()[0]
    garden.store().change(done.name, done.version, set={"status": "done"})
    garden.mail("Portal: new tasks")
    garden.run(read_answer(title="Check the portal"), match_answer("same", 1))
    assert len(garden.store().open()) == 1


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

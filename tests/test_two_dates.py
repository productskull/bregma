"""Scheduled is the day to work on a task, due the day it must be done."""

import datetime as dt

import pytest
from conftest import TODAY, write_settings
from task_helpers import make, store

from bregma import cli, tasks, workspace
from bregma.streak import record
from bregma.summary import day as card
from bregma.tasks import filters
from bregma.tasks.merge import merge

ONE_DATE = {"tasks": {"fields": {"due": "scheduled"}}}


def on(days):
    return (TODAY + dt.timedelta(days=days)).isoformat()


@pytest.mark.parametrize(
    ("scheduled", "due", "bucket", "today", "shown", "lifted"),
    [
        (-9, None, "today", True, "prioritized", "scheduled"),
        (0, None, "today", True, "prioritized", "scheduled"),
        (0, 30, "today", True, "prioritized", "scheduled"),
        (30, -1, "overdue", True, "prioritized", "due"),
        (-9, -1, "overdue", True, "prioritized", "due"),
        (None, 0, "today", True, "prioritized", "due"),
        (30, 5, "week", False, "prioritized", "due"),
        (7, None, "week", False, "prioritized", "scheduled"),
        (8, 30, "later", False, "backlog", None),
        (None, None, "none", False, "backlog", None),
    ],
)
def test_when_a_task_comes_up(garden, scheduled, due, bucket, today, shown, lifted):
    dates = {"scheduled": scheduled, "due": due}
    make(garden, "a.md", title="A", **{k: on(v) for k, v in dates.items() if v is not None})
    task = store(garden).get("a.md")
    assert task.bucket(TODAY) == bucket
    assert filters.in_focus(task, "today", TODAY) is today
    assert (task.shown_priority, task.lifted_by) == (shown, lifted)


def test_only_a_last_day_is_overdue(garden):
    make(garden, "a.md", title="A", scheduled=on(-9))
    make(garden, "b.md", title="B", due=on(-1), scheduled=on(-9))
    make(garden, "c.md", title="C", due=on(3))
    numbers = tasks.summary(garden, workspace.load(garden), TODAY)
    assert (numbers["overdue"], numbers["due_soon"]) == (1, 1)
    assert numbers["due"] == {"overdue": 1, "today": 1, "week": 1, "later": 0, "none": 0}
    assert record.buckets(store(garden).open(), TODAY) == {"overdue": 1, "soon": 2, "later": 0, "none": 0}
    late = filters.Filters(due=["overdue"])
    assert [t.name for t in store(garden).open() if filters.matches(t, late, TODAY)] == ["b.md"]


def test_the_card_says_planned_and_offers_tomorrow_where_it_helps(garden):
    write_settings(garden, {})
    make(garden, "a.md", title="A", scheduled=on(-9))
    make(garden, "b.md", title="B", due=on(-1))
    rows = {r.text: r for r in card.build(garden, TODAY).sections[0].rows}
    assert rows["A"].about == ["planned for Fri 01.03."] and rows["B"].about == ["1 day overdue"]
    assert [b.words for b in rows["A"].buttons] == ["Done", "Start", "Tomorrow"]
    assert [b.words for b in rows["B"].buttons] == ["Done", "Start"]


def test_a_workspace_with_one_date_stays_as_it_was(garden):
    write_settings(garden, ONE_DATE)
    path = make(garden, "a.md", title="A", scheduled=on(-1))
    settings = workspace.load(garden)
    assert settings.problems == [] and settings.fields["scheduled"] == ""
    task = store(garden).get("a.md")
    assert (task.due, task.scheduled, task.bucket(TODAY)) == (on(-1), None, "overdue")
    store(garden).change("a.md", None, {"due": on(4), "scheduled": None})
    assert f"scheduled: {on(4)}" in path.read_text() and "due:" not in path.read_text()
    with pytest.raises(tasks.Invalid, match="one date"):
        store(garden).change("a.md", None, {"scheduled": on(1)})
    with pytest.raises(tasks.Invalid, match="one date"):
        store(garden).create({"title": "B", "scheduled": on(1)})
    assert "due:" not in (garden / "tasks" / store(garden).create({"title": "B"}).name).read_text()
    row = card.build(garden, TODAY).sections[0].rows[0] if card.build(garden, TODAY).sections else None
    assert row is not None


def test_without_the_mapping_the_old_dates_are_plans(garden):
    make(garden, "a.md", title="A", scheduled=on(-1))
    task = store(garden).get("a.md")
    assert (task.scheduled, task.due) == (on(-1), None)
    write_settings(garden, {"tasks": {"fields": {"scheduled": "look_again"}}})
    assert workspace.load(garden).fields["scheduled"] == "look_again"


def test_one_side_plans_and_the_other_sets_the_last_day(garden):
    base = b"---\ntitle: A\nscheduled:\ndue:\n---\n"
    here = base.replace(b"scheduled:", b"scheduled: 2030-03-12")
    there = base.replace(b"due:", b"due: 2030-03-20")
    names = workspace.load(garden).fields
    made = merge(base, here, there, names, lambda q: None, lambda *a: None)
    assert made.open == [] and b"scheduled: 2030-03-12\ndue: 2030-03-20" in made.data


def test_the_terminal_knows_both(garden, capsys):
    where = ["--folder", str(garden)]
    assert cli.main(["task", "add", "Rake", *where, "--scheduled", "2030-03-12", "--due", "2030-03-20"]) == 0
    assert "scheduled 2030-03-12; due 2030-03-20" in capsys.readouterr().out
    assert cli.main(["task", "set", "rake", "scheduled=2030-03-14", *where]) == 0
    assert store(garden).get("rake.md").scheduled == "2030-03-14"


def test_setup_names_the_second_date_only_where_there_is_one(garden):
    from bregma.setup import plan

    for given, there in ((ONE_DATE, False), ({}, True)):
        write_settings(garden, given)
        text = plan._fill("a: {{field:scheduled}}\nb: {{field:due}}\n", None, workspace.load(garden))
        assert ("a: " in text) is there and "b: " in text

"""The days, the streak, and who writes them."""

import datetime as dt
import json

import pytest
from conftest import TODAY, write_settings
from task_helpers import make, store

from bregma import cli, streak
from bregma.store import Damaged


@pytest.fixture
def on(garden):
    write_settings(garden, {"streak": {"on": True}})
    return garden


def day(offset):
    return TODAY + dt.timedelta(days=offset)


def change(root, name, today=TODAY, **fields):
    s = store(root)
    s.today = today
    return s.change(name, s.get(name).version, fields)


def how(root, today=TODAY, back=0):
    """The mark of a day, seen from `today`."""
    found = {d["day"]: d["how"] for d in streak.overview(root, today)["week"]}
    return found[(today - dt.timedelta(days=back)).isoformat()]


def days(root):
    return json.loads((root / ".bregma" / "days.json").read_text())["days"]


def counts(root, of=TODAY):
    one = days(root)[of.isoformat()]
    return one["open"], one["end"], one["neutral"]


def test_off_until_it_is_set(garden, client):
    write_settings(garden, {})
    make(garden, "a.md", title="A")
    assert streak.overview(garden, TODAY) == {"on": False}
    assert client.get("/api/v1/tasks/summary").json()["streak"] == {"on": False}
    streak.touch(garden, TODAY)
    assert not (garden / ".bregma" / "days.json").exists()


def test_closing_counts_growth_breaks_and_quiet_days_are_skipped(on):
    for name in "abcd":
        make(on, f"{name}.md", title=name)
    for offset, name in ((-6, "a"), (-4, "b")):  # nothing on day -5
        streak.look(on, day(offset))
        change(on, f"{name}.md", day(offset), status="done")
        streak.look(on, day(offset))
    assert streak.overview(on, day(-4))["streak"] == 2
    streak.look(on, day(-3))
    make(on, "e.md", title="e")
    make(on, "f.md", title="f")
    change(on, "c.md", day(-3), status="done")
    assert how(on, day(-3)) == "grew" and streak.overview(on, day(-3))["streak"] == 0
    streak.look(on, day(-2))
    change(on, "d.md", day(-2), status="done")
    assert streak.overview(on, day(-2))["streak"] == 1


def test_triage_is_not_growth(on):
    for i in range(5):
        make(on, f"mail-{i}.md", title=f"Mail {i}", priority="untriaged")
    make(on, "a.md", title="A")
    streak.look(on, TODAY)
    change(on, "a.md", status="done")
    for i in range(5):
        change(on, f"mail-{i}.md", priority="backlog")
    assert how(on) == "good"  # also before the next look
    streak.look(on, TODAY)
    streak.look(on, TODAY)
    assert how(on) == "good" and counts(on) == (1, 5, 5)
    make(on, "b.md", title="B")
    assert how(on) == "good"  # one closed, one new, the triaged ones left out
    make(on, "c.md", title="C")
    assert how(on) == "grew"


def test_a_reopened_task_no_longer_counts_and_counts_again_when_finished(on):
    make(on, "a.md", title="A")
    streak.look(on, TODAY)
    change(on, "a.md", status="done")
    assert how(on) == "good"
    change(on, "a.md", status="open")
    assert how(on) == "quiet"
    change(on, "a.md", status="done")
    assert how(on) == "good"


def test_dropping_shrinks_but_is_not_an_achievement(on):
    make(on, "a.md", title="A")
    streak.look(on, TODAY)
    change(on, "a.md", status="dropped")
    assert how(on) == "quiet"


def test_a_night_change_belongs_to_the_day_before_and_a_gap_to_none(on):
    make(on, "a.md", title="A")
    streak.look(on, day(-1))
    make(on, "b.md", title="B")
    streak.look(on, TODAY)
    assert days(on)[day(-1).isoformat()]["end"] == 2 and how(on, back=1) == "grew"
    make(on, "c.md", title="C")
    streak.look(on, day(5))  # a holiday: nobody looked
    assert days(on)[TODAY.isoformat()]["end"] == 2


def test_tasks_brought_in_from_elsewhere_can_be_neutral(on):
    make(on, "a.md", title="A")
    make(on, "b.md", title="B")
    streak.look(on, TODAY)
    change(on, "a.md", status="done")
    for i in range(3):
        make(on, f"old-{i}.md", title=f"Old {i}")
    streak.look(on, TODAY, neutral=True)
    assert how(on) == "good"


def test_a_look_writes_only_when_something_changed(on):
    make(on, "a.md", title="A")
    streak.look(on, TODAY)
    path = on / ".bregma" / "days.json"
    before = path.stat().st_mtime_ns
    streak.look(on, TODAY)
    assert path.stat().st_mtime_ns == before
    streak.look(on, day(-3))  # a clock that is behind
    assert path.stat().st_mtime_ns == before


def test_a_damaged_file_is_named_and_left(on, client):
    path = on / ".bregma" / "days.json"
    for text in ("{", "[]", '{"days": {"x": {}}, "last": null}', '{"days": {}, "last": {"day": 3}}'):
        path.write_text(text)
        assert "days.json" in client.get("/api/v1/tasks/summary").json()["streak"]["problem"]
        with pytest.raises(Damaged):
            streak.look(on, TODAY)
        streak.touch(on, TODAY)
        assert path.read_text() == text


def test_the_page_writes_the_days_unless_a_job_does(on, client):
    make(on, "a.md", title="A")
    make(on, "m.md", title="M", priority="untriaged")

    def patch(name, **fields):
        version = client.get(f"/api/v1/tasks/{name}").json()["version"]
        head = {"X-Bregma-Token": client.token}
        answer = client.patch(f"/api/v1/tasks/{name}", json={"version": version, "set": fields}, headers=head)
        assert answer.status_code == 200

    patch("m.md", priority="backlog")
    patch("a.md", status="done")
    got = client.get("/api/v1/tasks/summary").json()["streak"]
    assert (got["streak"], got["closed_this_week"]) == (1, 1)
    assert counts(on) == (1, 1, 1)

    write_settings(on, {"streak": {"on": True, "by": "job"}})
    before = (on / ".bregma" / "days.json").read_bytes()
    patch("m.md", status="done")
    assert (on / ".bregma" / "days.json").read_bytes() == before
    assert client.get("/api/v1/tasks/summary").json()["streak"]["streak"] == 1


def test_a_command_counts_too(on, capsys):
    make(on, "a.md", title="A")
    assert cli.main(["task", "done", "a", "--folder", str(on)]) == 0
    capsys.readouterr()
    assert cli.main(["streak", str(on)]) == 0
    assert "Streak: 1 day. Closed this week: 1." in capsys.readouterr().out
    assert cli.main(["streak", str(on), "--look", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["streak"] == 1
    assert cli.main(["streak", str(on), "--neutral"]) == 2
    write_settings(on, {})
    assert cli.main(["streak", str(on)]) == 1


def test_days_from_an_older_log_keep_their_number(on):
    old = {"open": 3, "end": 3, "neutral": 0, "closed": 2}
    data = {"schema": 1, "days": {day(-1).isoformat(): old}, "last": None}
    (on / ".bregma" / "days.json").write_text(json.dumps(data))
    assert streak.overview(on, TODAY)["streak"] == 1

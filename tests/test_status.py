import datetime as dt
import json
import sys

import pytest
from conftest import write_settings

from bregma import cli
from bregma.status import models, watch
from bregma.status.check import check
from bregma.status.report import overview
from bregma.status.schedule import Schedule
from bregma.status.settings import Stop, load

NOW = dt.datetime(2030, 3, 13, 9, 0)  # a Wednesday
WATER = {"id": "water", "name": "Watering", "when": "0 7 * * *", "log": "water.log", "done": "all watered"}
LISTED = [
    {"id": "claude-fern-3", "name": "Fern 3", "line": "fern", "released": "2030-02-01"},
    {"id": "claude-fern-2-20290101", "name": "Fern 2", "line": "fern", "released": "2029-01-01"},
    {"id": "claude-ivy-9", "name": "Ivy 9", "line": "ivy", "released": "2030-03-01"},
]
LISTED = [{"retired": False, "active": True, "retires": None} | one for one in LISTED]


def python(code):
    return [sys.executable, "-c", code]


@pytest.fixture
def shed(garden, monkeypatch):
    """Settings for one machine, and a check at a given time."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    class Shed:
        root = garden
        report = garden / ".bregma/status-shed.json"

        def set(self, **machine):
            write_settings(garden, {"status": {"machines": {"shed": machine}}})

        def log(self, *lines, name="water.log"):
            (garden / name).write_text("".join(f"{line}\n" for line in lines))

        def check(self, now=NOW):
            found, self.wrote, self.trouble = check(garden, load(garden, "shed"), now)
            return [one["text"] for one in found]

        def job(self, now=NOW):
            return watch.look(garden, load(garden, "shed").jobs[0], now)

    return Shed()


@pytest.mark.parametrize(
    ("line", "last"),
    [
        ("0 7 * * *", "2030-03-13 07:00"),
        ("0 10 * * *", "2030-03-12 10:00"),
        ("*/15 6-23 * * *", "2030-03-13 09:00"),
        ("5 8 * * 1", "2030-03-11 08:05"),
        ("0 8 * * 0", "2030-03-10 08:00"),
        ("0 8 * * 7", "2030-03-10 08:00"),
        ("15 7 1 * *", "2030-03-01 07:15"),
        ("15 20 8-15 * *", "2030-03-12 20:15"),
        ("0 9 15 * *", "2030-02-15 09:00"),
        ("0 0 1 * 2", "2030-03-12 00:00"),
        ("0 0 29 2 *", "2028-02-29 00:00"),
        ("30 6,8 * * *", "2030-03-13 08:30"),
    ],
)
def test_when_a_job_was_last_due(line, last):
    assert Schedule.parse(line).last(NOW) == dt.datetime.fromisoformat(last)


@pytest.mark.parametrize(
    "line", ["", "* * * *", "60 * * * *", "a * * * *", "*/0 * * * *", "5-1 * * * *", "@daily"]
)
def test_what_is_not_a_cron_line(line):
    with pytest.raises(ValueError):
        Schedule.parse(line)


@pytest.mark.parametrize(
    ("lines", "state"),
    [
        (["2030-03-13 07:00:09 | INFO | w | all watered"], "fine"),
        (["2030-03-12 07:00:09 | INFO | w | all watered"], "late"),
        (["2030-03-13 08:59:00 | INFO | w | a test wrote this"], "late"),
        ([], "late"),
        (
            ["2030-03-13 07:00:09 | INFO | w | all watered", "2030-03-13 07:00:09 | ERROR | w | hose"],
            "failed",
        ),
        (["2030-03-13 07:00:09 | ERROR | w | hose", "2030-03-13 07:00:09 | INFO | w | all watered"], "fine"),
        (['{"started": "2030-03-13T07:00:01", "said": "all watered"}'], "fine"),
        (["2031-01-01 07:00:00 | INFO | w | all watered"], "late"),
    ],
)
def test_a_job_is_judged_by_its_finishing_line(shed, lines, state):
    shed.set(jobs=[WATER])
    shed.log(*lines)
    assert shed.job()["state"] == state


def test_a_job_has_time_to_finish(shed):
    shed.set(jobs=[WATER | {"grace": 60}])
    shed.log("2030-03-12 07:00:09 | INFO | w | all watered")
    assert shed.job(NOW.replace(hour=7, minute=59))["state"] == "fine"
    assert shed.job(NOW.replace(hour=8, minute=0))["state"] == "late"


def test_the_rotated_log_counts(shed):
    shed.set(jobs=[WATER])
    shed.log("2030-03-13 07:00:09 | INFO | w | all watered", name="water.log.1")
    shed.log()
    assert shed.job()["state"] == "fine"


def test_a_file_that_was_touched(shed):
    shed.set(jobs=[{"id": "copy", "when": "*/15 * * * *", "file": "copy.lock"}])
    assert shed.job(dt.datetime.now())["state"] == "unknown"
    shed.log(name="copy.lock")
    assert shed.job(dt.datetime.now())["state"] == "fine"
    assert shed.job(dt.datetime.now() + dt.timedelta(hours=2))["state"] == "late"


@pytest.mark.parametrize(
    "patch",
    [{"when": "daily"}, {"when": 7}, {"done": "("}, {"done": None}, {"log": "../out.log"},
     {"log": "gone.log"},     {"grace": -1}, {"command": "rm x"}],
)  # fmt: skip
def test_what_cannot_be_judged_is_never_fine(shed, patch):
    shed.set(jobs=[WATER | patch])
    shed.log("2030-03-13 07:00:09 | INFO | w | all watered")
    assert shed.job()["state"] == "unknown"
    assert shed.check() == ["Watering cannot be judged"]


def test_a_command_has_to_fail_twice(shed):
    door = {
        "id": "door",
        "name": "Door",
        "command": python("print('stuck'); print('more'); raise SystemExit(1)"),
    }
    shed.set(jobs=[door | {"fix": "ssh shed door"}])
    assert shed.check() == []
    assert shed.check(NOW + dt.timedelta(minutes=15)) == ["Door failed"]
    [job] = json.loads(shed.report.read_text())["jobs"]
    assert (job["note"], job["fix"]) == ("stuck", "ssh shed door")
    shed.set(jobs=[door | {"command": python("")}])
    assert shed.check(NOW + dt.timedelta(minutes=30)) == []
    shed.set(jobs=[door])
    assert shed.check(NOW + dt.timedelta(minutes=45)) == []


def test_a_command_that_does_not_end_or_exist(shed, monkeypatch):
    monkeypatch.setattr(watch, "SECONDS", 0.2)
    assert watch.call(python("import time; time.sleep(9)"), shed.root)[0] is None
    code, words = watch.call(["no-such-program"], shed.root)
    assert code is None and "could not be started" in words


def test_sign_ins(shed):
    def claude(**answer):
        code = python(f"print({json.dumps(json.dumps(answer))})")
        shed.set(sign_ins=[{"name": "Claude", "command": code, "ok": "in", "until": "ends"}])

    claude(**{"in": True, "ends": "2030-06-01T10:00:00.5Z", "mail": "robin@example.com"})
    assert shed.check() == []
    assert "robin" not in shed.report.read_text()
    claude(**{"in": True, "ends": "2030-03-27T10:00:00Z"})
    assert shed.check() == ["Claude: the sign-in ends on 27.03.2030"]
    claude(**{"in": False})
    assert shed.check(NOW + dt.timedelta(minutes=15)) == []
    assert shed.check(NOW + dt.timedelta(minutes=30)) == ["Claude is signed out"]
    claude(other=1)
    assert shed.check(NOW + dt.timedelta(minutes=45)) == ["Claude: the sign-in cannot be checked"]


def test_the_report_is_written_only_when_something_changed(shed):
    shed.set(jobs=[WATER])
    shed.log("2030-03-13 07:00:09 | INFO | w | all watered")
    shed.check()
    assert shed.wrote
    first = shed.report.read_text()
    shed.check(NOW + dt.timedelta(minutes=15))
    assert not shed.wrote and shed.report.read_text() == first
    shed.check(NOW.replace(hour=20, minute=15))
    assert shed.wrote
    shed.check(NOW.replace(hour=20, minute=30))
    assert not shed.wrote
    assert shed.check(NOW + dt.timedelta(days=1)) == ["Watering did not run in time"]
    assert shed.wrote


def test_a_problem_keeps_the_time_it_began(shed):
    shed.set(jobs=[WATER])
    shed.log()
    shed.check()
    shed.check(NOW + dt.timedelta(days=2))
    assert json.loads(shed.report.read_text())["jobs"][0]["since"].startswith("2030-03-13T07:00:00")


def test_alerts_on_a_change_and_once_a_day(shed):
    out = shed.root / "told.txt"
    post = python(f"import sys; open({str(out)!r}, 'a').write(sys.stdin.read() + '=')")
    told = lambda: out.read_text().count("=") if out.exists() else 0  # noqa: E731
    shed.set(jobs=[WATER | {"fix": "ssh shed water"}], alert=post)
    shed.log("2030-03-13 07:00:09 | INFO | w | all watered")
    shed.check()
    assert told() == 0
    shed.log()
    shed.check(NOW + dt.timedelta(minutes=15))
    assert (
        "Watering did not run in time, since 13.03. 07:00" in out.read_text()
        and "ssh shed water" in out.read_text()
    )
    shed.check(NOW + dt.timedelta(hours=20))
    assert told() == 1
    shed.check(NOW + dt.timedelta(hours=25))
    assert told() == 2
    shed.log("2030-03-14 11:00:09 | INFO | w | all watered")
    shed.check(NOW + dt.timedelta(hours=27))
    assert told() == 3 and "All fine again: shed" in out.read_text()
    shed.check(NOW + dt.timedelta(hours=28))
    assert told() == 3


def test_an_alert_that_failed_is_tried_again(shed):
    shed.set(jobs=[WATER], alert=python("print('no net'); raise SystemExit(1)"))
    shed.log()
    for minutes in (0, 15):
        shed.check(NOW + dt.timedelta(minutes=minutes))
        assert shed.trouble == "The alert could not be sent: no net"


def test_models(shed, monkeypatch):
    monkeypatch.setattr(models, "fetch", lambda: LISTED)
    use = {"in": "water.py", "find": 'MODEL = "([^"]+)"'}
    shed.set(jobs=[WATER], models=[use | {"name": "Watering", "job": "water"}, use | {"name": "Weeds"}])
    shed.log("2030-03-13 07:00:09 | INFO | w | all watered")
    (shed.root / "water.py").write_text('MODEL = "claude-fern-2"')
    assert shed.check() == []
    [machine] = overview(shed.root, NOW.astimezone())["machines"]
    assert machine["newer"] == [{"model": "Fern 2", "newer": "Fern 3", "used_by": ["Watering", "Weeds"]}]
    assert machine["jobs"][0]["model"] == "Fern 2"
    (shed.root / "water.py").write_text('MODEL = "claude-fern-1"')
    assert shed.check() == ["The Claude API does not know claude-fern-1."]
    (shed.root / "water.py").write_text("")
    assert len(shed.check()) == 2


@pytest.mark.parametrize(
    ("patch", "problem"),
    [
        ({"retired": True, "active": False}, "Ivy 9 is retired. Calls to it fail."),
        ({"active": False, "retires": "2030-04-01"}, "Ivy 9 retires on 01.04.2030."),
        ({"active": False, "retires": "2030-09-01"}, None),
        ({}, None),
    ],
)
def test_a_model_that_goes_away(patch, problem):
    said = models.judge("claude-ivy-9", [LISTED[2] | patch], NOW.date())
    assert (said["problem"], said["newer"]) == (problem, None)


def test_the_list_of_models_is_taken_as_the_api_gives_it():
    given = {
        "id": "claude-fern-3",
        "display_name": "Fern 3",
        "created_at": "2030-02-01T00:00:00Z",
        "line": "fern",
        "lifecycle": "deprecated",
        "retires_at": "2030-05-01T00:00:00Z",
    }
    assert models._plain(given) == LISTED[0] | {"active": False, "retires": "2030-05-01"}


def problems(root, now=NOW):
    return [p["text"] for m in overview(root, now.astimezone())["machines"] for p in m["problems"]]


def test_a_missing_old_or_damaged_report_is_a_problem(shed):
    assert overview(shed.root, NOW.astimezone())["machines"] == []
    shed.set(jobs=[WATER])
    assert problems(shed.root) == ["Nothing heard from shed yet"]
    shed.log("2030-03-13 07:00:09 | INFO | w | all watered")
    shed.check()
    assert problems(shed.root) == []
    assert problems(shed.root, NOW + dt.timedelta(hours=27)) == ["Nothing heard from shed"]
    good = json.loads(shed.report.read_text())
    for bad in ("{", "[]", json.dumps(good | {"jobs": [{"id": 1}]}), json.dumps(good | {"schema": 2})):
        shed.report.write_text(bad)
        [text] = problems(shed.root)
        assert "status-shed.json" in text


def test_the_server_runs_no_command(client, garden):
    ran = garden / "ran"
    door = {"id": "door", "command": python(f"open({str(ran)!r}, 'w')")}
    write_settings(garden, {"status": {"machines": {"shed": {"jobs": [door], "alert": door["command"]}}}})
    answer = client.get("/api/v1/status").json()
    assert [m["name"] for m in answer["machines"]] == ["shed"]
    assert not ran.exists() and not (garden / ".bregma/status-shed.json").exists()


@pytest.mark.parametrize(
    "machine",
    [{"jobs": {}}, {"jobs": [{"id": "A b"}]}, {"jobs": [WATER, WATER]}, {"alert": "x"}, {"report": ["25:00"]},
     {"sign_ins": [{}]}, {"models": [{"name": "x", "in": "y", "find": "no group"}]}],
)  # fmt: skip
def test_settings_that_stop_the_check(shed, machine):
    shed.set(**machine)
    with pytest.raises(Stop):
        load(shed.root, "shed")


def test_the_command(shed, capsys):
    shed.set(jobs=[WATER])
    assert cli.main(["status", "check", str(shed.root), "--machine", "shed"]) == 0
    assert "1 problem, report written." in capsys.readouterr().out
    assert cli.main(["status", "check", str(shed.root), "--machine", "barn"]) == 1
    assert "no machine barn" in capsys.readouterr().err

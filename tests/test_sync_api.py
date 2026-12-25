"""When a sync runs, what the page is told, and what the calls refuse."""

import json
import threading

import pytest
from task_helpers import make

from bregma.sync.git import SyncProblem
from bregma.sync.run import AFTER_FAILURE, SOON, Syncer

QUESTION = {
    "id": "q1", "name": "rake.md", "title": "Rake", "field": "due",
    "here": "2030-04-01", "there": "2030-05-01", "both": False,
}  # fmt: skip


class Work:
    """Stands in for the sync itself. Each run gives the next outcome."""

    def __init__(self, *outcomes):
        self.outcomes, self.runs, self.go = list(outcomes), 0, threading.Event()
        self.go.set()
        self.seen = []

    def __call__(self, root, answer):
        self.go.wait(5)
        self.runs += 1
        self.seen.append(answer("q1"))
        outcome = self.outcomes.pop(0) if self.outcomes else []
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def settle(syncer):
    for thread in threading.enumerate():
        if thread.name == "sync":
            thread.join(5)
    assert not syncer.state()["running"]


@pytest.fixture
def on(garden):
    (garden / ".bregma").mkdir()
    (garden / ".bregma" / "workspace.json").write_text('{"sync": {"git": true}}')
    return garden


def test_off_until_it_is_set(garden):
    work = Work()
    syncer = Syncer(garden, work)
    syncer.start(asked=True)
    syncer.touch()
    assert work.runs == 0 and syncer._timer is None and syncer.state()["on"] is False


def test_a_setting_that_is_not_true_or_false_is_named(garden, client):
    (garden / ".bregma").mkdir()
    (garden / ".bregma" / "workspace.json").write_text('{"sync": {"git": "yes"}}')
    assert client.get("/api/v1/sync").json()["on"] is False
    assert "sync.git" in client.get("/api/v1/bootstrap").json()["problems"][0]


def test_coming_back_soon_does_nothing_and_asking_always_runs(on):
    work, clock = Work(), Clock()
    syncer = Syncer(on, work, clock=clock)
    syncer.start()
    settle(syncer)
    assert work.runs == 1 and syncer.state()["last"]
    syncer.start()
    settle(syncer)
    assert work.runs == 1
    syncer.start(asked=True)
    settle(syncer)
    clock.now += SOON
    syncer.start()
    settle(syncer)
    assert work.runs == 3


def test_after_a_failure_the_automatic_ones_wait(on):
    work, clock = Work(SyncProblem("offline", "Not there."), ValueError("secret detail")), Clock()
    syncer = Syncer(on, work, clock=clock)
    syncer.start()
    settle(syncer)
    assert syncer.state()["problem"] == {"code": "offline", "message": "Not there.", "files": []}
    clock.now += AFTER_FAILURE - 1
    syncer.start()
    settle(syncer)
    assert work.runs == 1
    syncer.start(asked=True)
    settle(syncer)
    assert syncer.state()["problem"]["code"] == "failed" and "secret" not in str(syncer.state())
    clock.now += AFTER_FAILURE
    syncer.start()
    settle(syncer)
    assert work.runs == 3 and syncer.state()["problem"] is None


def test_asking_while_one_runs_adds_one_more(on):
    work = Work()
    work.go.clear()
    syncer = Syncer(on, work)
    for _ in range(3):
        syncer.start(asked=True)
    assert syncer.state()["running"]
    work.go.set()
    for _ in range(2):
        for thread in [t for t in threading.enumerate() if t.name == "sync"]:
            thread.join(5)
    settle(syncer)
    assert work.runs == 2


def test_a_change_starts_one_sync_after_a_quiet_while(on):
    ran = threading.Event()
    syncer = Syncer(on, lambda root, answer: ran.set() or [], delay=0.05)
    syncer.touch()
    syncer.touch()
    assert ran.wait(5)
    settle(syncer)


@pytest.fixture
def call(client):
    def send(path, body, **headers):
        sent = {"X-Bregma-Token": client.token, "Content-Type": "application/json", **headers}
        return client.post(f"/api/v1{path}", content=json.dumps(body), headers=sent)

    return send


def test_every_write_in_the_app_counts_as_a_change_and_a_refused_one_does_not(on, app, client, call):
    make(on, "rake.md", title="Rake")
    touched = []
    app.state.sync.touch = lambda: touched.append(1)
    assert call("/tasks", {"title": ""}).status_code == 422 and touched == []
    assert call("/tasks", {"title": "Dig"}).status_code == 201 and touched == [1]
    client.get("/api/v1/tasks")
    call("/sync", {"asked": False})
    assert touched == [1]


def test_questions_are_answered_through_the_page(on, app, client, call):
    work = app.state.sync.work = Work([QUESTION], [])
    assert call("/sync", {"asked": True}).status_code == 200
    settle(app.state.sync)
    state = client.get("/api/v1/sync").json()
    assert set(state) == {"on", "running", "last", "problem", "questions"}
    assert state["questions"] == [QUESTION] and state["last"] is None

    def refused(answers):
        answer = call("/sync/answers", {"answers": answers})
        return answer.status_code, answer.json()["error"]["code"]

    assert call("/sync", {"asked": False}).status_code == 200  # coming back asks nothing new
    settle(app.state.sync)
    assert work.runs == 1
    assert refused([]) == (422, "invalid")
    assert refused(["q1"]) == (422, "invalid")
    assert refused([{"id": "q1", "take": "both"}]) == (422, "invalid")
    assert refused([{"id": "other", "take": "here"}]) == (409, "changed")
    assert work.runs == 1
    assert call("/sync/answers", {"answers": [{"id": "q1", "take": "there"}]}).status_code == 200
    settle(app.state.sync)
    state = client.get("/api/v1/sync").json()
    assert work.seen == [None, "there"] and state["questions"] == [] and state["last"]


def test_the_calls_need_the_session_the_token_and_the_right_shape(anon, call):
    assert call("/sync", {"asked": "yes"}).status_code == 422
    assert call("/sync", {}).status_code == 422
    assert call("/sync", {"asked": True}, **{"X-Bregma-Token": "x"}).status_code == 403
    anon.cookies.clear()
    assert anon.get("/api/v1/sync").status_code == 401

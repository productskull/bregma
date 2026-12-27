"""Section 8 of TASKS.md: the calls, their shapes and what they refuse."""

import json
import unicodedata
from urllib.parse import quote

import pytest
from conftest import BASE, snapshot
from task_helpers import make, put

KEYS = {
    "name", "version", "editable", "title", "status", "status_raw", "priority", "priority_raw",
    "shown_priority", "lifted_by", "scheduled", "scheduled_raw", "due", "due_raw", "project", "assignee",
    "waiting_on", "tags", "completed", "checks", "place",
}  # fmt: skip


@pytest.fixture
def send(client):
    def call(method, path, body=None, **headers):
        sent = {"X-Bregma-Token": client.token, "Content-Type": "application/json", **headers}
        content = b"" if body is None else json.dumps(body)
        return client.request(method, f"/api/v1{path}", content=content, headers=sent)

    return call


def code(answer):
    return answer.status_code, answer.json()["error"]["code"]


def test_a_task_is_added_changed_finished_and_undone(send, client, garden):
    answer = send("POST", "/tasks", {"title": "Pay the invoice", "due": "2030-03-12", "note": "- [ ] a"})
    assert answer.status_code == 201
    task = answer.json()["task"]
    assert set(task) == KEYS
    assert task["name"] == "pay-the-invoice.md" and task["priority"] == "backlog"
    assert (task["shown_priority"], task["lifted_by"]) == ("prioritized", "due")
    assert task["checks"] == {"done": 0, "total": 1} and task["assignee"] == [] and task["place"] is None

    full = client.get(f"/api/v1/tasks/{task['name']}").json()
    assert set(full) == KEYS | {"note", "other"} and full["note"] == "- [ ] a"

    ticked = send(
        "POST",
        f"/tasks/{task['name']}/check",
        {"version": task["version"], "line": 0, "text": "- [ ] a", "checked": True},
    ).json()
    assert ticked["task"]["note"] == "- [x] a"

    done = send(
        "PATCH", f"/tasks/{task['name']}", {"version": ticked["task"]["version"], "set": {"status": "done"}}
    ).json()
    assert done["task"]["status"] == "done" and done["task"]["completed"] == "2030-03-10"
    listed = client.get("/api/v1/tasks").json()
    assert set(listed) == {"today", "folder", "two_dates", "tasks", "finished", "bad_dates", "unreadable"}
    assert listed["tasks"] == [] and [t["name"] for t in listed["finished"]] == [task["name"]]

    back = send("POST", f"/undo/{done['undo']}")
    assert back.json()["task"]["status"] == "open"
    assert (garden / "tasks" / task["name"]).is_file()
    assert code(send("POST", f"/undo/{done['undo']}")) == (410, "gone")
    added = send("POST", "/tasks", {"title": "Rake"}).json()
    assert send("POST", f"/undo/{added['undo']}").json() == {"task": None}


def test_a_changed_file_answers_with_what_is_there_now(send, garden):
    path = make(garden, "a.md", title="A")
    body = {"version": "old", "set": {"status": "done"}}
    answer = send("PATCH", "/tasks/a.md", body)
    assert code(answer) == (409, "changed") and answer.json()["task"]["title"] == "A"
    path.unlink()
    answer = send("PATCH", "/tasks/a.md", body)
    assert code(answer) == (409, "changed") and answer.json()["task"] is None


def test_an_undo_after_an_edit_is_gone(send, garden):
    version = send("POST", "/tasks", {"title": "A"}).json()["task"]["version"]
    undo = send("PATCH", "/tasks/a.md", {"version": version, "note": "x"}).json()["undo"]
    put(garden, "a.md", "---\n---\n")
    assert code(send("POST", f"/undo/{undo}")) == (410, "gone")


def test_wrong_bodies_are_refused(send, garden):
    make(garden, "a.md", title="A")
    for method, path, body in [
        ("POST", "/tasks", {}),
        ("POST", "/tasks", {"title": "A", "colour": "red"}),
        ("POST", "/tasks", {"title": "A", "note": 3}),
        ("POST", "/tasks", {"title": "A", "status": "done"}),
        ("PATCH", "/tasks/a.md", {"version": "x"}),
        ("PATCH", "/tasks/a.md", {"set": {}}),
        ("PATCH", "/tasks/a.md", {"version": "x", "set": [1]}),
        ("PUT", "/tasks/order", {"name": "a.md", "above": "b"}),
        ("PUT", "/views", {"version": "default", "views": {}}),
    ]:
        assert code(send(method, path, body)) == (422, "invalid"), body
    assert code(send("PATCH", "/tasks/no.md", {"version": "x", "set": {}})) == (409, "changed")
    assert code(send("POST", "/tasks", [1])) == (400, "bad_request")


def test_every_write_needs_the_token_the_type_and_the_own_origin(client, send, anon, garden):
    make(garden, "a.md", title="A")
    before = snapshot(garden)
    calls = [
        ("POST", "/tasks"),
        ("PATCH", "/tasks/a.md"),
        ("POST", "/tasks/a.md/check"),
        ("POST", "/undo/abc"),
        ("PUT", "/tasks/order"),
        ("PUT", "/views"),
    ]
    for method, path in calls:
        for headers in [{"X-Bregma-Token": "no"}, {"Origin": "http://127.0.0.1:9999"}]:
            assert code(send(method, path, {"title": "x"}, **headers)) == (403, "refused")
        if not path.startswith("/undo"):
            assert code(send(method, path, {}, **{"Content-Type": "text/plain"})) == (415, "not_json")
    client.cookies.clear()
    for method, path in calls:
        assert code(send(method, path, {})) == (401, "signed_out")
    assert snapshot(garden) == before


def test_reading_writes_nothing(client, garden):
    make(garden, "a.md", title="A")
    make(garden, "b.md", folder="tasks/archive", title="B", status="done", completed="2030-03-09")
    before = snapshot(garden)
    for path in ["/tasks", "/tasks/a.md", "/tasks/b.md", "/views", "/tasks/summary"]:
        assert client.get(f"/api/v1{path}").status_code == 200
    assert snapshot(garden) == before


def test_a_name_from_a_request_stays_in_the_folder(client, send, garden):
    make(garden, "secret.md", folder=".", title="Secret")
    make(garden, ".hidden.md", title="Hidden")
    for name in ["..%2Fsecret.md", "%2E%2E%2Fsecret.md", ".hidden.md", "secret.md", "x%00.md", "a%5Cb.md"]:
        assert client.get(f"/api/v1/tasks/{name}", headers={"Origin": BASE}).status_code == 404
        assert send("PATCH", f"/tasks/{name}", {"version": "x", "set": {}}).status_code in (404, 409)


def test_a_composed_name_finds_a_decomposed_file(client, garden):
    make(garden, unicodedata.normalize("NFD", "bäume.md"), title="Trees")
    assert client.get(f"/api/v1/tasks/{quote('bäume.md')}").json()["title"] == "Trees"


def test_the_order_is_saved(send, garden):
    make(garden, "a.md", title="A")
    make(garden, "b.md", title="B")
    answer = send("PUT", "/tasks/order", {"name": "b.md", "above": [], "before": "a.md"})
    assert answer.json() == {"order": ["b.md"]}
    assert json.loads((garden / ".bregma" / "order.json").read_text()) == ["b.md"]


def test_the_five_views_are_served_without_a_file(client, garden):
    got = client.get("/api/v1/views").json()
    assert [v["id"] for v in got["views"]] == ["triage", "today", "week", "waiting", "all"]
    assert got["views"] == got["defaults"] and got["version"] == "default"
    assert not (garden / ".bregma").exists()


def test_views_are_saved_with_their_version(client, send):
    got = client.get("/api/v1/views").json()
    house = {"id": "house", "name": "House", "filters": {"project": ["house", ""]}}
    saved = send("PUT", "/views", {"version": got["version"], "views": [house, *got["views"]]})
    assert saved.status_code == 200 and saved.json()["views"][0]["layout"] == "list"
    assert client.get("/api/v1/views").json()["version"] == saved.json()["version"]
    assert code(send("PUT", "/views", {"version": got["version"], "views": []})) == (409, "changed")
    assert send("PUT", "/views", {"version": saved.json()["version"], "views": []}).json()["views"] == []


@pytest.mark.parametrize(
    "change",
    [
        {"id": "Bad Id"}, {"id": "x" * 41}, {"id": 1}, {"name": ""}, {"name": "x" * 41}, {"name": "a\nb"},
        {"layout": "grid"}, {"group": "colour"}, {"lanes": "status"}, {"sort": "size"}, {"show": ["x"]},
        {"show": "due"}, {"extra": 1}, {"filters": {"focus": "soon"}}, {"filters": {"status": ["x"]}},
        {"filters": {"priority": "critical"}}, {"filters": {"due": ["soon"]}}, {"filters": {"colour": []}},
        {"filters": {"text": 1}}, {"filters": {"project": [1]}}, {"filters": []},
    ],
)  # fmt: skip
def test_every_value_of_a_view_is_checked(send, garden, change):
    view = {"id": "a", "name": "A", **change}
    assert code(send("PUT", "/views", {"version": "default", "views": [view]})) == (422, "invalid")
    assert not (garden / ".bregma").exists()


def test_at_most_30_views_with_their_own_ids(send):
    many = [{"id": f"v{n}", "name": "V"} for n in range(31)]
    assert code(send("PUT", "/views", {"version": "default", "views": many})) == (422, "invalid")
    assert code(send("PUT", "/views", {"version": "default", "views": many[:1] * 2})) == (422, "invalid")


def test_a_damaged_views_file_is_left_alone(client, send, garden):
    for text in ["{nope", "[]", '{"views": [{"id": "!"}]}']:
        put(garden, "views.json", text, folder=".bregma")
        assert client.get("/api/v1/views").json()["version"] == "default"
        answer = send("PUT", "/views", {"version": "default", "views": []})
        assert code(answer) == (409, "damaged")
        assert (garden / ".bregma" / "views.json").read_text() == text

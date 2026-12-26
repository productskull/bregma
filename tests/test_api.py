import json

from conftest import BASE, snapshot, write_settings

from bregma import __version__
from bregma.server.running import Code


def code(answer):
    return answer.status_code, answer.json()["error"]["code"]


def test_bootstrap_describes_a_fresh_folder(client, garden):
    data = client.get("/api/v1/bootstrap").json()
    assert data["app"] == {"version": __version__, "updated": False}
    assert data["workspace"]["name"] == "garden"
    assert data["workspace"]["path"] == str(garden)
    folders = data["workspace"]["folders"]
    keys = ["inbox", "tasks", "projects", "people", "notes", "reference", "tools", "sources", "wiki"]
    assert [f["key"] for f in folders] == keys
    assert [f["key"] for f in folders if f["exists"]] == ["tasks"]
    assert data["theme"] == {
        "base": "slate", "hue": None, "mode": "system", "density": "comfortable", "zoom": 100
    }  # fmt: skip
    assert data["options"]["zooms"] == [90, 100, 110, 125]
    assert data["problems"] == []


def test_says_when_the_code_on_disk_is_newer_than_the_server(app, client, tmp_path):
    package = tmp_path / "package"
    (package / "server").mkdir(parents=True)
    (package / "server" / "app.py").write_text("old")
    app.state.code = Code(package)

    def updated():
        return client.get("/api/v1/bootstrap").json()["app"]["updated"]

    assert updated() is False
    (package / "notes.txt").write_text("not code")
    assert updated() is False
    (package / "server" / "app.py").write_text("new")
    assert updated() is True
    (package / "server" / "app.py").write_text("old")
    assert updated() is False
    (package / "status.py").write_text("added")
    assert updated() is True


def test_opening_and_reading_leaves_the_folder_unchanged(client, garden):
    (garden / "tasks" / "prune.md").write_text("---\nstatus: open\n---\n")
    before = snapshot(garden)
    for path in ("/", "/theme.css", "/api/v1/bootstrap", "/api/v1/tasks/summary"):
        assert client.get(path).status_code == 200
    assert snapshot(garden) == before


def test_api_calls_need_a_session(anon):
    for path in ["/api/v1/bootstrap", "/api/v1/tasks/summary", "/api/v1/nothing"]:
        assert code(anon.get(path)) == (401, "signed_out")


def test_unknown_api_addresses_are_not_found(client):
    for path in ["/api", "/api/v1/nothing", "/api/v2/bootstrap", "/api/v1/bootstrap/"]:
        assert code(client.get(path)) == (404, "not_found")


def test_wrong_methods_are_not_allowed(client):
    for method, path in [
        ("POST", "/api/v1/bootstrap"),
        ("DELETE", "/api/v1/tasks/summary"),
        ("GET", "/api/v1/theme"),
        ("FOO", "/api/v1/theme"),
    ]:
        assert code(client.request(method, path)) == (405, "not_allowed")


def test_saving_the_look_creates_only_the_settings_file(put_theme, client, garden):
    answer = put_theme()
    look = {"base": "teal", "hue": None, "mode": "dark", "density": "compact", "zoom": 110}
    assert answer.json() == look
    assert sorted(str(p.relative_to(garden)) for p in garden.rglob("*")) == [
        ".bregma", ".bregma/workspace.json", "tasks"
    ]  # fmt: skip
    saved = json.loads((garden / ".bregma" / "workspace.json").read_text())
    assert saved["schema"] == 1
    assert client.get("/api/v1/bootstrap").json()["theme"] == look
    css = client.get("/theme.css")
    assert "color-scheme:dark" in css.text and "zoom:1.1" in css.text
    assert css.headers["content-type"].startswith("text/css")


def test_a_custom_hue_is_saved_and_removed_again(put_theme, garden):
    assert put_theme({"base": "custom", "hue": 42}).json()["hue"] == 42
    assert put_theme().json()["hue"] is None
    saved = json.loads((garden / ".bregma" / "workspace.json").read_text())
    assert "hue" not in saved["theme"]


def test_saving_keeps_what_the_app_does_not_know(put_theme, garden):
    write_settings(garden, {"name": "Plot", "later": {"a": 1}, "theme": {"extra": True}})
    assert put_theme().status_code == 200
    saved = json.loads((garden / ".bregma" / "workspace.json").read_text())
    assert saved["name"] == "Plot" and saved["later"] == {"a": 1}
    assert saved["theme"]["extra"] is True and saved["theme"]["base"] == "teal"


def test_a_value_that_breaks_a_rule_is_invalid(put_theme, garden):
    for change in [
        {"base": "plaid"},
        {"base": ["teal"]},
        {"base": "custom"},
        {"base": "custom", "hue": 360},
        {"base": "custom", "hue": 1.5},
        {"hue": 10},
        {"mode": "dim"},
        {"density": 3},
        {"zoom": 101},
        {"zoom": "100"},
        {"zoom": True},
        {"extra": 1},
    ]:
        assert code(put_theme(change)) == (422, "invalid")
        assert not (garden / ".bregma").exists()


def test_all_five_values_are_needed(put_theme):
    assert code(put_theme('{"base": "teal"}')) == (422, "invalid")


def test_a_body_that_is_not_a_json_object_is_a_bad_request(put_theme):
    twice, deep = '{"a":1,"a":2}', "[" * 100000
    for body in ["not json", "[1]", '"x"', '{"zoom": NaN}', '{"zoom": 1e999}', twice, b"\xff", deep]:
        assert code(put_theme(body)) == (400, "bad_request")


def test_another_content_type_is_refused(put_theme):
    assert code(put_theme(**{"Content-Type": "text/plain"})) == (415, "not_json")


def test_a_large_body_is_refused(put_theme):
    assert code(put_theme("x" * (1024 * 1024 + 1))) == (413, "too_large")


def test_a_large_body_without_a_length_is_refused_while_it_arrives(client):
    def chunks():
        for _ in range(40):
            yield b" " * 65536

    headers = {"X-Bregma-Token": client.token, "Content-Type": "application/json", "Origin": BASE}
    assert code(client.put("/api/v1/theme", content=chunks(), headers=headers)) == (413, "too_large")


def test_a_damaged_file_is_named_and_never_overwritten(put_theme, client, garden):
    for text in ["{nope", "[]", '{"a":1,"a":2}', '{"zoom": NaN}']:
        write_settings(garden, text)
        data = client.get("/api/v1/bootstrap").json()
        assert data["theme"]["base"] == "slate"
        assert ".bregma/workspace.json" in data["problems"][0]
        answer = put_theme()
        assert code(answer) == (409, "damaged")
        assert ".bregma/workspace.json" in answer.json()["error"]["message"]
        assert (garden / ".bregma" / "workspace.json").read_text() == text


def test_a_hand_edit_shows_without_a_restart(client, garden):
    write_settings(garden, {"name": "Allotment", "theme": {"base": "rose", "zoom": 125}})
    data = client.get("/api/v1/bootstrap").json()
    assert data["workspace"]["name"] == "Allotment" and data["theme"]["base"] == "rose"
    assert "zoom:1.25" in client.get("/theme.css").text


def test_bad_hand_edited_values_are_ignored_and_named(client, garden):
    write_settings(
        garden,
        {
            "name": "\ud800",
            "folders": {"tasks": 5, "notes": "x" * 600, "inbox": "bad\u0000name"},
            "tasks": {"fields": {"status": [], "due": "a:b"}},
            "theme": {"base": {}, "mode": 1, "density": None, "zoom": 100.0},
        },
    )
    data = client.get("/api/v1/bootstrap").json()
    assert data["workspace"]["name"] == "garden"
    assert data["theme"]["base"] == "slate" and data["theme"]["zoom"] == 100
    named = " ".join(data["problems"])
    for key in ("name", "folders.tasks", "folders.notes", "folders.inbox", "tasks.fields.status",
                "tasks.fields.due", "theme.base", "theme.mode", "theme.density", "theme.zoom"):  # fmt: skip
        assert key in named
    assert client.get("/theme.css").status_code == 200
    assert client.get("/api/v1/tasks/summary").status_code == 200


def test_settings_of_the_wrong_shape_never_break_the_app(client, garden):
    for value in [[], "x", {"folders": [], "tasks": 3, "theme": "dark"}]:
        write_settings(garden, value)
        assert client.get("/api/v1/bootstrap").json()["problems"]


def test_a_mapped_folder_outside_the_workspace_counts_as_missing(client, garden, tmp_path):
    (tmp_path / "beyond").mkdir()
    (tmp_path / "beyond" / "weed.md").write_text("---\n---\n")
    (garden / "link").symlink_to(tmp_path / "beyond")
    for mapped in ["..", "../beyond", "/etc", "link", "beds/../.."]:
        write_settings(garden, {"folders": {"tasks": mapped}})
        data = client.get("/api/v1/tasks/summary").json()
        assert data["folder"] == {"path": mapped, "exists": False}
        assert data["open"] == 0
        assert "folders.tasks" in client.get("/api/v1/bootstrap").json()["problems"][0]

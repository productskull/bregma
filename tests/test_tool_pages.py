"""docs/TOOLS.md, section 5, and the still image of SUMMARY.md, section 3."""

import json

import pytest
from conftest import write_settings
from test_tools import CARD, allowed, make, tool_cli  # noqa: F401

from bregma import kit, workspace
from bregma.chat import Wrong, from_json, render, send, still
from bregma.chat.card import words
from bregma.chat.settings import Chat, Stop
from bregma.tools import describe, run

BARS = {
    "title": "Frogs </script>",
    "bars": [
        {
            "title": "By pond",
            "items": [{"name": "Big", "value": 12}, {"name": "Reed", "value": 3.5, "critical": True}],
        }
    ],
}


@pytest.fixture
def built(web):
    (web / "kit").mkdir()
    (web / "kit/kit.css").write_text("@font-face{src:url(/fonts/leaf.woff2)}")
    (web / "kit/kit.js").write_text("const a = '</script><!--';")
    return web


@pytest.fixture
def paged(garden, make):  # noqa: F811
    def tool(text="<p>Pond</p>", **more):
        (garden / "tools/frogs").mkdir(parents=True, exist_ok=True)
        (garden / "tools/frogs/page.html").write_text(text)
        return make(page="page.html", **more)

    return tool


def test_the_page_comes_sealed_off_and_whole(garden, paged, built, client):
    allowed(garden, paged())
    got = client.get("/tool-page/frogs", headers={"Sec-Fetch-Dest": "iframe"})
    assert got.status_code == 200 and "<p>Pond</p>" in got.text
    policy = got.headers["content-security-policy"]
    assert policy.startswith("sandbox allow-scripts allow-forms; default-src 'none';")
    assert "allow-same-origin" not in policy and "frame-ancestors 'self'" in policy
    assert "http" not in policy and "connect-src" not in policy
    assert got.headers["x-frame-options"] == "SAMEORIGIN"
    # nothing is loaded from an address, and the script cannot end early
    assert "/fonts/" not in got.text and "data:font/woff2;base64," in got.text
    assert got.text.count("</script>") == 1
    assert client.get("/tools").headers["x-frame-options"] == "DENY"


def test_the_page_needs_the_yes_the_sign_in_and_the_frame(garden, paged, built, client, anon):
    tool = paged()
    assert client.get("/tool-page/frogs").status_code == 409
    allowed(garden, tool)
    assert client.get("/tool-page/frogs", headers={"Sec-Fetch-Dest": "document"}).status_code == 403
    assert client.get("/tool-page/nothing").status_code == 409
    (tool.folder / "page.html").write_text("<p>Other</p>")
    assert client.get("/tool-page/frogs").status_code == 409
    anon.cookies.clear()
    assert anon.get("/tool-page/frogs").status_code == 401


def test_a_page_alone_needs_a_yes_too(garden, paged):
    tool = paged(run=None)
    assert run.state(garden, tool) == "new"
    assert run.state(garden, allowed(garden, tool)) == "ready"


@pytest.mark.parametrize("name", ["../page.html", "page.txt", "missing.html", 3])
def test_a_page_is_a_file_beside_it(make, name):  # noqa: F811
    assert "page" in make(page=name).problem


def test_what_the_tool_left_for_its_page(garden, paged, client):
    tool = paged()
    address = "/api/v1/tools/frogs/data"
    assert client.get(address).json() == {"data": None}
    (tool.folder / "data").mkdir()
    (tool.folder / "data/page.json").write_text('[{"frog": "Kim"}]')
    assert client.get(address).json() == {"data": [{"frog": "Kim"}]}
    (tool.folder / "data/page.json").write_text("{")
    assert client.get(address).status_code == 409
    (tool.folder / "data/page.json").unlink()
    (tool.folder / "data/page.json").symlink_to(garden / ".bregma")
    assert client.get(address).json() == {"data": None}


def test_a_new_tool_with_a_page_works_from_the_start(garden, capsys):
    (garden / "tools").mkdir()
    assert tool_cli(garden, "new", "week", "--name", "Week", "--about", "This week.", "--page") == 0
    assert tool_cli(garden, "try", "week") == 0
    tool = describe.get(garden, "week")
    assert "bregma.data()" in describe.page(tool) and describe.page_data(tool) == []


# Charts and stills -----------------------------------------------------------------------------


def test_a_chart_is_text_in_a_chat_and_the_terminal():
    text = words(from_json(BARS))
    assert "Big   ████████████ 12" in text and "Reed  ████ 3.5" in text


def test_both_chats_get_the_chart_as_text(garden):
    for chat in ("discord", "slack"):
        assert "████ 3.5" in json.dumps(
            render(chat, from_json(BARS), workspace.load(garden)), ensure_ascii=False
        )


@pytest.mark.parametrize("value", [-1, "3", True, None, float("inf")])
def test_a_bar_needs_a_number(value):
    with pytest.raises(Wrong):
        from_json({"title": "x", "bars": [{"title": "y", "items": [{"name": "a", "value": value}]}]})


def test_the_text_for_a_still_reaches_nothing_and_outside_text_stays_text(garden, built, monkeypatch):
    monkeypatch.setattr(kit.document, "__kwdefaults__", {"mode": None, "web": built})
    text = still.page(BARS, workspace.load(garden))
    assert "default-src 'none'" in text and "Frogs \\u003c/script>" in text
    assert "color-scheme:dark" in text


def test_a_still_without_a_browser_says_so(monkeypatch, tmp_path):
    monkeypatch.setattr(still.shutil, "which", lambda name: None)
    monkeypatch.setattr(still, "APPS", ())
    with pytest.raises(still.NoStill, match="needs Chrome"):
        still.browser()


def test_a_still_is_sent_as_a_form(garden):
    write_settings(garden, {})
    sent = send.request(garden, Chat("discord", channel="12345"), from_json(BARS), "t", b"PNG\r\n1")
    kind = sent.get_header("Content-type")
    line = kind.removeprefix("multipart/form-data; boundary=").encode()
    first, second = sent.data.split(b"--" + line)[1:3]
    embed = json.loads(first.split(b"\r\n\r\n", 1)[1])["embeds"][0]
    assert embed["image"] == {"url": "attachment://card.png"} and "description" not in embed
    assert second.split(b"\r\n\r\n", 1)[1] == b"PNG\r\n1\r\n" and sent.data.endswith(b"--" + line + b"--\r\n")
    with pytest.raises(Stop):
        send.request(garden, Chat("slack"), from_json(CARD), "https://hooks.slack.com/services/a", b"x")

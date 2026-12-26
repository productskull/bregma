"""The summary and its two chats. Nothing here reaches the network."""

import datetime as dt
import io
import json
import urllib.error

import pytest
from conftest import TODAY, write_settings
from task_helpers import make

from bregma import chat, cli, streak, theme, workspace
from bregma.chat import card, discord, send, settings, slack
from bregma.summary import day as message
from bregma.summary import week


def shown(chat_name, root, made, buttons=False):
    return chat.render(chat_name, made, workspace.load(root), buttons)


def day(offset):
    return (TODAY + dt.timedelta(days=offset)).isoformat()


@pytest.fixture
def busy(garden):
    write_settings(garden, {"name": "Garden", "streak": {"on": True}})
    make(garden, "crit.md", title="Fix the *pump*", priority="critical", project="beds")
    make(garden, "late.md", title="Late @everyone <!channel>", due=day(-1), status="in-progress")
    for i in range(6):
        make(garden, f"today-{i}.md", title=f"Today {i}", due=day(0))
    make(garden, "soon.md", title="Soon", due=day(7))
    make(garden, "far.md", title="Far", due=day(8))
    make(garden, "chosen.md", title="Chosen", priority="prioritized")
    make(garden, "mail.md", title="Mail", priority="untriaged", due=day(0))
    return garden


def test_what_is_in_it(busy):
    m = message.build(busy, TODAY)
    assert m.title == "Garden, Sun 10.03.2030"
    assert m.numbers == [
        ("Open", "11"),
        ("Overdue", "1"),
        ("Due in 7 days", "7"),
        ("Waiting", "0"),
        ("To triage", "1"),
        ("Streak", "0 days, 0 closed this week"),
    ]
    got = {s.title: [r.text for r in s.rows] for s in m.sections}
    assert got["Now"] == ["Fix the *pump*", "Late @everyone <!channel>", "Today 0", "Today 1", "Today 2"]
    assert got["Also for today"] == ["Today 3", "Today 4", "Today 5"]
    assert got["Next 7 days"] == ["Soon"] and got["Prioritized, no date"] == ["Chosen"]
    now = m.sections[0].rows
    assert [[b.words for b in r.buttons] for r in now[:3]] == [
        ["Done", "Start"],
        ["Done"],
        ["Done", "Start"],
    ]
    assert now[1].about == ["1 day overdue", "started"] and now[0].about == ["critical", "beds"]


def test_a_quiet_day(garden):
    write_settings(garden, {})
    m = message.build(garden, TODAY)
    assert (m.sections, m.block) == ([], [])
    assert "Nothing is planned or due." in card.words(m)
    assert "Nothing is planned or due." in shown("discord", garden, m)["embeds"][1]["description"]
    assert "Nothing is planned or due." in json.dumps(shown("slack", garden, m))


def test_discord_gets_buttons_only_when_a_bot_listens(busy):
    m = message.build(busy, TODAY)
    assert shown("discord", busy, m)["components"] == []
    made = shown("discord", busy, m, True)
    assert [len(r["components"]) for r in made["components"]] == [2, 1, 2, 2, 2]
    assert made["components"][0]["components"][0]["custom_id"] == "task:done:crit"
    body = made["embeds"][1]["description"]
    assert "\\*pump\\*" in body and "\\@everyone" in body and "\\<!channel" in body
    assert made["allowed_mentions"] == {"parse": []}


def test_slack_shows_outside_text_as_text(busy):
    words = json.dumps(shown("slack", busy, message.build(busy, TODAY)), ensure_ascii=False)
    assert "&lt;!channel&gt;" in words and "<!channel>" not in words and "*pump*" not in words


def test_many_long_titles_fit(garden):
    write_settings(garden, {"streak": {"on": True}})
    for i in range(80):
        make(garden, f"{'x' * 90}-{i}.md", title="**" * 200, due=day(i % 7 - 3), project="_" * 60)
    m = message.build(garden, TODAY)
    made = shown("discord", garden, m, True)
    assert (
        len(made["embeds"][1]["description"]) <= discord.TEXT and "more" in made["embeds"][1]["description"]
    )
    assert all(len(b["custom_id"]) <= 100 for r in made["components"] for b in r["components"])
    blocks = shown("slack", garden, m)["blocks"]
    assert len(blocks) <= 50 and all(len(b["text"]["text"]) <= slack.TEXT for b in blocks if "text" in b)


@pytest.mark.parametrize(
    "given, words",
    [
        (None, "No chat"),
        ({"to": "fax"}, "chat.to"),
        ({"to": "slack", "token": "x"}, "does not belong"),
        ({"to": "slack"}, "one of token_env"),
        ({"to": "slack", "token_env": "A", "token_command": ["b"]}, "one of token_env"),
        ({"to": "slack", "token_env": "A B"}, "name of a variable"),
        ({"to": "slack", "token_command": "op read"}, "list of words"),
        ({"to": "discord", "token_env": "A", "channel": 5}, "chat.channel"),
        ({"to": "discord", "token_env": "A", "channel": "1/../2"}, "chat.channel"),
    ],
)
def test_settings_that_cannot_be_used(garden, given, words):
    write_settings(garden, {"chat": given} if given else {})
    with pytest.raises(settings.Stop, match=words):
        settings.load(garden)


class Net:
    def __init__(self, monkeypatch, problem=None):
        self.sent, self.problem = [], problem
        monkeypatch.setattr(send.urllib.request, "build_opener", lambda *a: self)

    def open(self, ask, timeout):
        self.sent.append(ask)
        if self.problem:
            raise self.problem
        return io.BytesIO(b"")


def test_sending_to_each_chat(busy, monkeypatch, capsys):
    net = Net(monkeypatch)
    monkeypatch.setenv("CHAT_TOKEN", "abc.def")
    wanted = {"to": "discord", "channel": "123456", "token_env": "CHAT_TOKEN", "buttons": True}
    write_settings(busy, {"chat": wanted})
    assert cli.main(["summary", str(busy), "--send"]) == 0
    ask = net.sent[0]
    assert ask.full_url == "https://discord.com/api/v10/channels/123456/messages"
    assert ask.get_header("Authorization") == "Bot abc.def" and json.loads(ask.data)["components"]

    write_settings(busy, {"chat": {"to": "slack", "token_env": "CHAT_TOKEN"}})
    assert cli.main(["summary", str(busy), "--send"]) == 1  # not a webhook's address
    for wrong in ("https://hooks.slack.com.example.org/services/a", "http://hooks.slack.com/services/a"):
        monkeypatch.setenv("CHAT_TOKEN", wrong)
        assert cli.main(["summary", str(busy), "--send"]) == 1
    assert len(net.sent) == 1
    monkeypatch.setenv("CHAT_TOKEN", "https://hooks.slack.com/services/T1/B2/c3")
    assert cli.main(["summary", str(busy), "--send"]) == 0
    assert "blocks" in json.loads(net.sent[1].data)
    assert "c3" not in capsys.readouterr().err


def test_a_refusal_never_shows_the_secret(busy, monkeypatch, capsys):
    address = "https://hooks.slack.com/services/T1/B2/geheim"
    monkeypatch.setenv("CHAT_TOKEN", address)
    write_settings(busy, {"chat": {"to": "slack", "token_env": "CHAT_TOKEN"}})
    for problem in (urllib.error.HTTPError(address, 403, "x", {}, None), OSError(address)):
        Net(monkeypatch, problem)
        assert cli.main(["summary", str(busy), "--send"]) == 1
        err = capsys.readouterr().err
        assert "Slack" in err and "geheim" not in err


def test_showing_sends_nothing(busy, monkeypatch, capsys):
    net = Net(monkeypatch)
    assert cli.main(["summary", str(busy)]) == 0
    assert cli.main(["summary", str(busy), "--payload", "discord", "--buttons"]) == 0
    assert '"embeds"' in capsys.readouterr().out and not net.sent


@pytest.mark.parametrize("base, mode", [("teal", "system"), ("rose", "light"), ("rose", "dark")])
def test_the_card_has_the_colour_of_the_workspace(garden, base, mode):
    write_settings(garden, {"theme": {"base": base, "mode": mode}})
    look = theme.resolve({"base": base, "mode": mode})
    accent = look.tokens("light" if mode == "light" else "dark")["accent"]
    made = shown("discord", garden, message.build(garden, TODAY))
    assert {e["color"] for e in made["embeds"]} == {int(accent[1:], 16)}


MONDAY = dt.date(2030, 3, 11)


def finished(root, name, on, **fields):
    make(root, name, folder="tasks/archive", title=name, status="done", completed=on, **fields)


def test_the_week_that_ended(garden):
    write_settings(garden, {"streak": {"on": True}})
    finished(garden, "a.md", "2030-03-04", priority="critical")
    finished(garden, "b.md", "2030-03-10", due="2030-03-10")  # on time, lifted by its date
    finished(garden, "c.md", "2030-03-08", due="2030-03-06")  # late
    finished(garden, "d.md", "2030-03-09")
    finished(garden, "e.md", "2030-03-03")  # the week before
    finished(garden, "f.md", "2030-03-11")  # today
    make(garden, "gone.md", folder="tasks/archive", title="G", status="dropped", completed="2030-03-05")
    make(garden, "open.md", title="Open", due="2030-03-07")
    make(garden, "old.md", title="Old", due="2030-01-01")
    m = week.build(garden, MONDAY)
    numbers = dict(m.numbers)
    assert m.title == "garden, week 10"
    assert numbers["Closed"] == "4, 3 more than the week before\n1 critical, 2 prioritized, 1 other"
    assert numbers["Due dates kept"] == "1 of 3" and numbers["Open now"] == "2"
    assert [r.text for r in m.sections[0].rows] == ["Old"]
    assert m.block[0] == "Mo Tu We Th Fr Sa Su" and len(m.block) == 2
    assert "week 10" in shown("discord", garden, m)["embeds"][0]["title"]


def test_an_empty_week(garden):
    write_settings(garden, {})
    m = week.build(garden, MONDAY)
    assert dict(m.numbers)["Closed"] == "0, as many as the week before" and m.sections == []
    assert "Nothing is 14 days past its date." in shown("discord", garden, m)["embeds"][1]["description"]


def test_the_history_for_charts(busy, capsys):
    streak.look(busy, TODAY - dt.timedelta(days=1))
    finished(busy, "x.md", day(-1))
    make(busy, "none.md", title="None")
    got = streak.history(busy, TODAY, 3)
    assert [d["day"] for d in got] == [day(-2), day(-1), day(0)]
    assert got[0]["due"] is None and got[1]["closed"] == 1
    assert got[1]["due"] == {"overdue": 0, "soon": 7, "later": 2, "none": 2}
    assert got[2]["due"] == {"overdue": 1, "soon": 7, "later": 1, "none": 3}
    assert cli.main(["summary", str(busy), "--data"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["days"]) == 100 and out["colours"]["accent"].startswith("#")


OUTSIDE = {
    "title": "Mail",
    "numbers": [["New", "1"]],
    "sections": [
        {
            "title": "New tasks",
            "rows": [
                {
                    "text": "Pay *it*",
                    "about": ["no date"],
                    "lines": ["From: Robin <!here>"],
                    "number": 1,
                    "buttons": [{"id": "mail:drop:1", "words": "Drop", "kind": "danger"}],
                }
            ],
        }
    ],
    "image": "chart.png",
}


def test_any_program_can_have_a_card(garden, monkeypatch, capsys):
    write_settings(garden, {"theme": {"base": "rose"}})

    def ask(data, *args):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(raw)))
        return cli.main(["card", str(garden), *args]), capsys.readouterr()

    code, out = ask(OUTSIDE, "--payload", "discord", "--buttons")
    made = json.loads(out.out)
    assert code == 0 and made["embeds"][0]["image"] == {"url": "attachment://chart.png"}
    assert "**1**  Pay \\*it\\*  ·  no date\n-# From: Robin \\<!here\\>" in made["embeds"][1]["description"]
    button = made["components"][0]["components"][0]
    assert button == {"type": 2, "style": 4, "label": "1 Drop", "custom_id": "mail:drop:1"}
    assert ask(OUTSIDE, "--payload", "slack")[0] == 0
    assert "1. Pay *it* (no date)" in ask(OUTSIDE)[1].out
    accent = theme.resolve({"base": "rose"}).tokens("dark")["accent"]
    assert made["embeds"][0]["color"] == int(accent[1:], 16)
    assert json.loads(ask(b"", "--colours")[1].out)["accent"] == accent
    for wrong in (
        b"{",
        [],
        {},
        {"title": 3},
        {"title": "x", "link": "y"},
        {"title": "x", "numbers": [["a"]]},
    ):
        code, out = ask(wrong, "--payload", "discord")
        assert code == 1 and out.err.startswith("bregma: ") and not out.out

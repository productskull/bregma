"""The summary and its two chats. Nothing here reaches the network."""

import datetime as dt
import io
import json
import urllib.error

import pytest
from conftest import TODAY, write_settings
from task_helpers import make

from bregma import cli
from bregma.summary import discord, message, send, settings, slack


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
    assert m.title == "Garden, Sun 10.03.2030" and m.tone == "critical"
    assert m.facts == ["11 open", "1 overdue", "1 to triage", "streak 0 days", "0 closed this week"]
    got = {s.title: [line.task for line in s.lines] for s in m.sections}
    assert got["Now"] == ["crit.md", "late.md", "today-0.md", "today-1.md", "today-2.md"]
    assert got["Also overdue or due today"] == ["today-3.md", "today-4.md", "today-5.md"]
    assert got["Due in 7 days"] == ["soon.md"] and got["Prioritized, no date"] == ["chosen.md"]
    now = m.sections[0].lines
    assert [line.can for line in now[:3]] == [
        ["done", "start"],
        ["done", "tomorrow"],
        ["done", "start", "tomorrow"],
    ]
    assert now[1].about == ["1 day overdue", "started"]


def test_a_quiet_day(garden):
    write_settings(garden, {})
    m = message.build(garden, TODAY)
    assert (m.tone, m.sections, m.week) == ("fine", [], [])
    assert "Nothing is due." in message.text(m)
    assert "Nothing is due." in discord.payload(m)["embeds"][0]["description"]
    assert "Nothing is due." in json.dumps(slack.payload(m))


def test_discord_gets_buttons_only_when_a_bot_listens(busy):
    m = message.build(busy, TODAY)
    assert discord.payload(m)["components"] == []
    made = discord.payload(m, buttons=True)
    assert [len(r["components"]) for r in made["components"]] == [2, 2, 3, 3, 3]
    assert made["components"][0]["components"][0]["custom_id"] == "task:done:crit"
    body = made["embeds"][0]["description"]
    assert "\\*pump\\*" in body and "\\@everyone" in body and "\\<!channel" in body
    assert made["allowed_mentions"] == {"parse": []}


def test_slack_shows_outside_text_as_text(busy):
    words = json.dumps(slack.payload(message.build(busy, TODAY)), ensure_ascii=False)
    assert "&lt;!channel&gt;" in words and "<!channel>" not in words and "*pump*" not in words


def test_many_long_titles_fit(garden):
    write_settings(garden, {"streak": {"on": True}})
    for i in range(80):
        make(garden, f"{'x' * 90}-{i}.md", title="**" * 200, due=day(i % 7 - 3), project="_" * 60)
    m = message.build(garden, TODAY)
    made = discord.payload(m, buttons=True)
    assert (
        len(made["embeds"][0]["description"]) <= discord.TEXT and "more" in made["embeds"][0]["description"]
    )
    assert all(len(b["custom_id"]) <= 100 for r in made["components"] for b in r["components"])
    blocks = slack.payload(m)["blocks"]
    assert len(blocks) <= 50 and all(len(b["text"]["text"]) <= slack.TEXT for b in blocks if "text" in b)


@pytest.mark.parametrize(
    "given, words",
    [
        (None, "No chat"),
        ({"to": "fax"}, "summary.to"),
        ({"to": "slack", "token": "x"}, "does not belong"),
        ({"to": "slack"}, "one of token_env"),
        ({"to": "slack", "token_env": "A", "token_command": ["b"]}, "one of token_env"),
        ({"to": "slack", "token_env": "A B"}, "name of a variable"),
        ({"to": "slack", "token_command": "op read"}, "list of words"),
        ({"to": "discord", "token_env": "A", "channel": 5}, "summary.channel"),
        ({"to": "discord", "token_env": "A", "channel": "1/../2"}, "summary.channel"),
    ],
)
def test_settings_that_cannot_be_used(garden, given, words):
    write_settings(garden, {"summary": given} if given else {})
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
    chat = {"to": "discord", "channel": "123456", "token_env": "CHAT_TOKEN", "buttons": True}
    write_settings(busy, {"summary": chat})
    assert cli.main(["summary", str(busy), "--send"]) == 0
    ask = net.sent[0]
    assert ask.full_url == "https://discord.com/api/v10/channels/123456/messages"
    assert ask.get_header("Authorization") == "Bot abc.def" and json.loads(ask.data)["components"]

    write_settings(busy, {"summary": {"to": "slack", "token_env": "CHAT_TOKEN"}})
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
    write_settings(busy, {"summary": {"to": "slack", "token_env": "CHAT_TOKEN"}})
    for problem in (urllib.error.HTTPError(address, 403, "x", {}, None), OSError(address)):
        Net(monkeypatch, problem)
        assert cli.main(["summary", str(busy), "--send"]) == 1
        err = capsys.readouterr().err
        assert "Slack" in err and "geheim" not in err


def test_showing_sends_nothing(busy, monkeypatch, capsys):
    net = Net(monkeypatch)
    assert cli.main(["summary", str(busy)]) == 0
    assert cli.main(["summary", str(busy), "--payload", "discord"]) == 0
    assert '"embeds"' in capsys.readouterr().out and not net.sent

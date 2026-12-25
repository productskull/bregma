"""The call to the model, the commands and the replay."""

import argparse
import json
import sys

import anthropic
import httpx2
import pytest
from mail_fixtures import Client, Garden, read_answer, response

from bregma.jobs.mail import Stop, cli
from bregma.jobs.mail.model import Model
from bregma.jobs.mail.replay import replay


@pytest.fixture
def garden(tmp_path, monkeypatch):
    monkeypatch.setenv("BREGMA_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return Garden(tmp_path / "garden")


def api_error(kind, status):
    request = httpx2.Request("POST", "http://example.org")
    return kind("x", response=httpx2.Response(status, request=request), body=None)


def command(*argv):
    parser = argparse.ArgumentParser()
    cli.add_parser(parser.add_subparsers(dest="command"))
    args = parser.parse_args(["mail", *argv])
    return args.func(args)


def test_the_request(garden):
    garden.mail()
    (garden.root / ".bregma/mail/prompt.md").write_text("I garden on weekends.")
    _, client = garden.run(read_answer())
    request = client.calls[0]
    assert request["model"] == "claude-haiku-5-5" and request["max_tokens"] == 4000
    assert request["output_config"]["effort"] == "low"
    assert request["output_config"]["format"]["type"] == "json_schema"
    assert not {"temperature", "top_p", "top_k", "fallbacks", "thinking"} & set(request)
    assert [m["role"] for m in request["messages"]] == ["user"]
    assert "About the reader\nI garden on weekends." in request["system"]


@pytest.mark.parametrize(
    "error",
    [
        api_error(anthropic.AuthenticationError, 401),
        api_error(anthropic.NotFoundError, 404),
        api_error(anthropic.PermissionDeniedError, 403),
    ],
)
def test_a_key_or_model_problem_stops_and_marks_nothing(garden, error):
    garden.mail()
    with pytest.raises(Stop):
        garden.run(error)
    assert garden.decisions() == []


@pytest.mark.parametrize(
    "error, reason",
    [
        (api_error(anthropic.RateLimitError, 429), "api error 429"),
        (anthropic.APIConnectionError(request=httpx2.Request("POST", "http://example.org")), "network fault"),
    ],
)
def test_passing_faults_fail_the_mail(garden, error, reason):
    garden.mail()
    garden.run(error)
    assert garden.decisions()[0]["reason"] == reason


def test_without_the_package_it_says_so(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)
    with pytest.raises(Stop, match="package is missing"):
        Model("m", "low").ready()


def test_run_prints_one_object_and_exit_codes(garden, monkeypatch, capsys):
    garden.mail()
    garden.mail("Another")
    client = Client(read_answer(), response(read_answer(), "refusal"))
    monkeypatch.setattr(Model, "ready", lambda self: setattr(self, "_client", client))
    assert command("run", str(garden.root), "--json") == 3
    out = json.loads(capsys.readouterr().out)
    assert len(out["created"]) == 1 and out["failed"] == 1 and out["model"] == "claude-haiku-5-5"


def test_run_without_a_key_does_nothing(garden, capsys):
    garden.mail()
    assert command("run", str(garden.root)) == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert garden.decisions() == []


def test_explain(garden, capsys):
    garden.mail("Hedge\x1b[31m delivery")
    garden.run(read_answer())
    assert command("explain", str(garden.root), "hedge") == 0
    out = capsys.readouterr().out
    assert "task: mail-2026-12-07" in out and "\x1b" not in out
    assert command("explain", str(garden.root), "roses") == 1


def test_replay_writes_only_outside(garden, tmp_path):
    garden.settings(prices={"in": 1.0, "out": 5.0})
    garden.task("bed.md")
    garden.task("mail-2026-12-02-old-0123abcd.md")
    garden.mail("Pipe | and *star*", "Please pay by 15.12.2026.")
    garden.mail(day="2026-12-09")
    garden.mail("Code", "Your sign-in code is 123456", day="2026-11-03")
    before = {p: p.read_bytes() for p in garden.root.rglob("*") if p.is_file()}
    answer = read_answer(due="2026-12-15", due_quote="by 15.12.2026")
    model = Model("claude-haiku-5-5", "low", Client(answer))
    out = tmp_path / "trial"
    text = replay(garden.root, str(out), since=_day("2026-11-01"), until=_day("2026-12-08"), model=model)
    report = text.read_text()
    assert before == {p: p.read_bytes() for p in garden.root.rglob("*") if p.is_file()}
    assert (out / "tasks/bed.md").exists() and not list((out / "tasks").glob("mail-2026-12-02*"))
    assert len(list((out / "tasks").glob("mail-*.md"))) == 1
    assert "## task (1)" in report and "## left_out (1)" in report and "Estimated cost" in report
    assert "Pipe \\| and \\*star\\*" in report and "15.12.2026" in report


def test_replay_refuses_a_folder_that_is_there_or_inside(garden, tmp_path):
    for out in (tmp_path, garden.root / "trial"):
        with pytest.raises(Stop):
            replay(garden.root, str(out), since=_day("2026-12-01"), until=None, model=Model("m", "low", 1))
    assert not (garden.root / "trial").exists()


def _day(text):
    import datetime

    return datetime.date.fromisoformat(text)

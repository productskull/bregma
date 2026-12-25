"""An invented garden workspace, fetched mails as files and a model that is not there."""

import datetime as dt
import hashlib
import json
import re
from types import SimpleNamespace

from bregma import workspace
from bregma.jobs.mail.model import Model
from bregma.jobs.mail.run import Run
from bregma.jobs.mail.settings import load
from bregma.tasks import TaskStore

NOW = dt.datetime(2026, 12, 10, 8, 0, tzinfo=dt.UTC)
NURSERY = "Nursery <billing@example.org>"


def read_answer(**over) -> dict:
    out = {
        "kind": "action",
        "title": "Pay the invoice of the nursery",
        "summary": "The nursery asks for payment of the hedge plants.",
        "due": "",
        "due_quote": "",
        "references": [],
        "project": "",
    }
    return out | over


def match_answer(decision="new", task=0) -> dict:
    return {"decision": decision, "task": task}


def response(data, stop="end_turn"):
    text = data if isinstance(data, str) else json.dumps(data)
    return SimpleNamespace(
        stop_reason=stop,
        content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=100, output_tokens=20),
    )


class Client:
    """Answers in turn: a dict, a response, an exception, or a function of the request."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []
        self.messages = self

    def create(self, **request):
        self.calls.append(request)
        answer = self.answers.pop(0)
        if callable(answer):
            answer = answer(request)
        if isinstance(answer, BaseException):
            raise answer
        return answer if isinstance(answer, SimpleNamespace) else response(answer)


class Garden:
    def __init__(self, root, **mail):
        self.root = root.resolve()
        for folder in (".bregma/mail", "tasks", "mail/raw"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        self.settings(**mail)
        self.count = 0

    def settings(self, **mail):
        data = {"mail": {"start": "2026-12-01", **mail}}
        (self.root / ".bregma/workspace.json").write_text(json.dumps(data))

    def rules(self, data):
        (self.root / ".bregma/mail/rules.json").write_text(json.dumps(data))

    def mail(self, subject="Your invoice", body="Please pay the invoice for the hedge.", **over):
        self.count += 1
        day = over.pop("day", "2026-12-07")
        data = {
            "message_id": f"<m{self.count}@example.org>",
            "date": f"{day}T09:{self.count:02d}:00+00:00",
            "from": NURSERY,
            "to": "gardener@example.org",
            "subject": subject,
            "body_text": body,
        } | over
        folder = self.root / "mail/raw" / day
        folder.mkdir(exist_ok=True)
        (folder / f"{self.count:03d}.json").write_text(json.dumps(data))
        return data["message_id"]

    def task(self, name, note="", **fields):
        return self.store().create({"title": "Water the beds", **fields}, note, name=name)

    def store(self):
        return TaskStore(self.root, workspace.load(self.root))

    def run(self, *answers, now=NOW, limit=None):
        client = Client(*answers)
        config = load(self.root)
        run = Run(config, self.store(), Model(config.model, config.effort, client), now=lambda: now)
        run.go(limit=limit)
        return run, client

    def names(self):
        return sorted(p.name for p in (self.root / "tasks").glob("*.md"))

    def decisions(self):
        out = []
        for path in sorted((self.root / "mail/decisions").glob("*.jsonl")):
            for line in path.read_text().splitlines():
                if re.match(r"\{.*\}$", line):
                    out.append(json.loads(line))
        return out


def hashed(message_id: str) -> str:
    return hashlib.md5(message_id.encode()).hexdigest()[:8]

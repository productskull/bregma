"""One mail: rules, reading, checking, matching, writing. Returns the decision to record."""

from dataclasses import dataclass, field

from ...dates import check
from ...tasks import Changed, Missing, NotEditable, TaskError
from . import prompts, rules
from .match import Board, Candidate, candidates
from .model import Failed, Model
from .source import Mail
from .text import (
    SUMMARY_LIMIT,
    TITLE_LIMIT,
    clean,
    is_reply_or_forward,
    mail_hash,
    marker,
    own_words,
    slug,
)


@dataclass
class Result:
    outcome: str  # task, news, same, info, none, left_out, failed
    reason: str = ""
    task: str = ""
    title: str = ""
    summary: str = ""
    due: str = ""
    due_quote: str = ""
    references: list[str] = field(default_factory=list)
    candidates: list[str] = field(default_factory=list)
    kind: str = ""  # of a left out mail
    tokens: list[int] = field(default_factory=lambda: [0, 0])

    def count(self, used: tuple[int, int]) -> None:
        self.tokens = [a + b for a, b in zip(self.tokens, used, strict=True)]


def task_name(prefix: str, mail: Mail) -> str:
    return f"{prefix}-{mail.day.isoformat()}-{slug(mail.subject)}-{mail_hash(mail.message_id)}.md"


class Pipeline:
    def __init__(self, config, store, board: Board, decisions, model: Model):
        self.config, self.store, self.board = config, store, board
        self.decisions, self.model = decisions, model

    def left_out(self, mail: Mail) -> Result | None:
        found = rules.decide(mail, self.config.rules)
        if found is None:
            return None
        return Result("left_out", found[1], kind=found[0])

    def recover(self, mail: Mail) -> Result | None:
        """A run that died after writing left a task behind: only the decision is missing."""
        name = task_name(self.config.prefix, mail)
        try:
            task = self.store.get(name)
            return Result("task", "found already written", task=name, title=task.title)
        except Missing:
            pass
        found = self.board.with_marker(marker(mail.message_id))
        if found is None:
            return None
        outcome = "task" if f"-{mail_hash(mail.message_id)}" in found.name else "news"
        return Result(outcome, "found already written", task=found.name, title=found.title)

    def handle(self, mail: Mail) -> Result:
        result = Result("failed")
        try:
            self._handle(mail, result)
        except Failed as err:
            result.count(err.tokens)
            result.outcome, result.reason = "failed", str(err)
        except TaskError as err:
            result.outcome, result.reason = "failed", f"the task could not be written: {err}"
        return result

    def _ask(self, result: Result, system: str, user: str, schema: dict) -> dict:
        answer, used = self.model.ask(system, user, schema)
        result.count(used)
        return answer

    def _handle(self, mail: Mail, result: Result) -> None:
        body = own_words(mail.subject, mail.body)
        projects = self.board.projects()
        invoice = rules.to_pay(mail, body)
        answer = self._ask(
            result,
            prompts.read_system(self.config.reader),
            prompts.read_user(mail, body, projects, invoice),
            prompts.READ_SCHEMA,
        )
        kind = "action" if invoice else answer["kind"]
        result.title = clean(answer["title"], TITLE_LIMIT) or clean(mail.subject, TITLE_LIMIT) or "Mail"
        result.summary = clean(answer["summary"], SUMMARY_LIMIT)
        text = f"{mail.subject}\n{body}"
        due, why = check(answer["due"], answer["due_quote"], text, mail.day)
        if due:
            result.due, result.due_quote = due.isoformat(), clean(answer["due_quote"], 200)
        result.reason = why
        squeezed = " ".join(text.split()).casefold()
        for ref in answer["references"][:10]:
            ref = clean(ref, 60) if isinstance(ref, str) else ""
            if len(ref) >= 4 and any(c.isdigit() for c in ref) and ref.casefold() in squeezed:
                result.references.append(ref)
        project = answer["project"] if answer["project"] in projects else ""
        if kind == "none":
            result.outcome = "none"
            return
        found = candidates(self.board, self.decisions, mail, result.title, result.references)
        result.candidates = [c.name for c in found]
        match, decision = self._match(mail, result, found) if found else (None, "new")
        if invoice and decision == "news":
            decision = "new"  # never only a line in the note of another task
        if kind == "action" and match and match.finished:
            decision = "new"  # finished once, asked again
        if decision == "same" and self._repeats(mail, result, match):
            result.outcome, result.task = "same", match.name
        elif decision in ("same", "news") and not match.finished and self._append(mail, result, match):
            result.outcome, result.task = "news", match.name
        elif kind == "info":
            result.outcome = "info"
            if match:
                result.reason = f"nothing asked, about {match.name}"
        else:
            self._create(mail, result, project, match)

    @staticmethod
    def _repeats(mail: Mail, result: Result, match: Candidate) -> bool:
        """The model may call a mail a repeat only when code sees nothing in it that is new."""
        known = f"{match.title}\n{match.note}".casefold()
        return (
            match.sure
            and not is_reply_or_forward(mail.subject)
            and all(r.casefold() in known for r in result.references)
        )

    def _match(self, mail: Mail, result: Result, found: list[Candidate]) -> tuple[Candidate | None, str]:
        listed = [
            f"{clean(c.title, TITLE_LIMIT)}{' (finished)' if c.finished else ''}\n{c.note[-500:]}"
            for c in found
        ]
        answer = self._ask(
            result,
            prompts.MATCH,
            prompts.match_user(result.title, result.summary, mail, listed),
            prompts.MATCH_SCHEMA,
        )
        if answer["decision"] == "new" and answer["task"] == 0:
            return None, "new"
        if not 1 <= answer["task"] <= len(found):
            raise Failed("unreadable answer: no such task")
        match = found[answer["task"] - 1]
        if answer["decision"] == "same" and not match.sure:
            return None, "new"  # titles that sound alike are not enough to drop a mail
        return match, answer["decision"]

    def _append(self, mail: Mail, result: Result, match: Candidate) -> bool:
        """False when the file cannot be changed; the mail then gets a task of its own."""
        line = (
            f"{mail.day:%d.%m.%Y} (from {clean(mail.sender, 120)}): "
            f"{result.summary or result.title} {marker(mail.message_id)}"
        )
        try:
            self.store.append_note(match.name, line)
        except NotEditable:
            return False
        self.board.forget()
        return True

    def _create(self, mail: Mail, result: Result, project: str, follows: Candidate | None) -> None:
        note = [
            f"From: {clean(mail.sender, 200)}",
            f"Subject: {clean(mail.subject, 200)}",
            f"Date of mail: {mail.day:%d.%m.%Y}",
            "",
            result.summary,
        ]
        if result.due_quote:
            note += ["", f'Date from the mail: "{result.due_quote}"']
        if result.references:
            note += ["", f"References: {', '.join(result.references)}"]
        if follows:
            words = "Follows the finished task" if follows.finished else "Belongs to the task"
            note += ["", f"{words} {follows.name}: {clean(follows.title, TITLE_LIMIT)}"]
            result.reason = f"{'follows' if follows.finished else 'belongs to'} {follows.name}"
        note += ["", marker(mail.message_id)]
        fields = {"title": result.title, "priority": "untriaged"}
        if result.due:
            fields["due"] = result.due
        if project:
            fields["project"] = project
        name = task_name(self.config.prefix, mail)
        try:
            self.store.create(fields, "\n".join(note) + "\n", name=name)
        except Changed:
            result.reason = "found already written"
        self.board.forget()
        result.outcome, result.task = "task", name

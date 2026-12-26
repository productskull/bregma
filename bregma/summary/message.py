"""The summary as data. It knows nothing of any chat; `discord` and `slack` put it into their words."""

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

from .. import streak, tasks, workspace
from ..tasks.model import LIFT_DAYS, Task

NUMBERED = 5  # tasks that get a number, and buttons where a chat has them
LINES = 15  # in one section

CRITICAL, OVERDUE, DUE, CHOSEN = "critical", "overdue", "due", "chosen"


@dataclass
class Line:
    task: str  # file name
    title: str
    about: list[str]
    kind: str
    number: int | None = None
    can: list[str] = field(default_factory=list)  # done, start, tomorrow


@dataclass
class Section:
    title: str
    lines: list[Line]
    more: int = 0


@dataclass
class Message:
    title: str
    tone: str  # "critical", "warn", "plain" or "fine"
    facts: list[str]
    sections: list[Section]
    week: list[dict] = field(default_factory=list)  # as streak.overview gives it
    footer: str = ""


def _when(due: dt.date, today: dt.date) -> str:
    days = (due - today).days
    if days < 0:
        return f"{-days} {'day' if days == -1 else 'days'} overdue"
    return {0: "today", 1: "tomorrow"}.get(days, due.strftime("%a %d.%m."))


def _line(task: Task, today: dt.date) -> Line:
    due = dt.date.fromisoformat(task.due) if task.due else None
    about = [task.project] if task.project else []
    if due:
        about.append(_when(due, today))
    if task.status == "in-progress":
        about.append("started")
    if task.status == "waiting":
        about.append(f"waiting on {task.waiting_on}" if task.waiting_on else "waiting")
    if task.priority == "critical":
        kind = CRITICAL
    elif due and due < today:
        kind = OVERDUE
    else:
        kind = DUE if due else CHOSEN
    return Line(task.name, task.title, about, kind)


def _section(title: str, found: list[Task], today: dt.date) -> Section:
    return Section(title, [_line(t, today) for t in found[:LINES]], max(0, len(found) - LINES))


def build(root: Path, today: dt.date | None = None) -> Message:
    settings = workspace.load(root)
    store = tasks.TaskStore(root, settings, today)
    today, every = store.today, store.open()
    numbers = tasks.summary(root, settings, today)
    live = [t for t in every if t.priority != "untriaged"]
    now, near = today.isoformat(), (today + dt.timedelta(days=LIFT_DAYS)).isoformat()

    pressing = [t for t in live if t.priority == "critical" or (t.due and t.due <= now)]
    pressing.sort(key=lambda t: (t.priority != "critical", t.due or "9999", t.title.casefold()))
    first, rest = pressing[:NUMBERED], pressing[NUMBERED:]
    top = _section("Now", first, today)
    for number, (line, task) in enumerate(zip(top.lines, first, strict=True), 1):
        line.number = number
        line.can = ["done"]
        if task.status != "in-progress":
            line.can.append("start")
        if task.due and task.due <= now:
            line.can.append("tomorrow")
    seen = {t.name for t in pressing}
    soon = [t for t in live if t.name not in seen and t.due and t.due <= near]
    soon.sort(key=lambda t: (t.due, t.title.casefold()))
    chosen = [t for t in live if t.name not in seen and not t.due and t.priority == "prioritized"]
    chosen.sort(key=lambda t: (t.status != "in-progress", t.title.casefold()))
    sections = [
        top,
        _section("Also overdue or due today", rest, today),
        _section(f"Due in {LIFT_DAYS} days", soon, today),
        _section("Prioritized, no date", chosen, today),
    ]

    if any(t.priority == "critical" for t in pressing):
        tone = "critical"
    else:
        tone = "warn" if pressing else "plain" if soon or chosen else "fine"
    facts = [f"{numbers['open']} open", f"{numbers['overdue']} overdue"]
    if numbers["untriaged"]:
        facts.append(f"{numbers['untriaged']} to triage")
    days = streak.overview(root, today)
    if days["on"] and not days["problem"]:
        run = days["streak"]
        facts += [
            f"streak {run} {'day' if run == 1 else 'days'}",
            f"{days['closed_this_week']} closed this week",
        ]
    skipped = store.unreadable
    return Message(
        title=f"{settings.name}, {today.strftime('%a %d.%m.%Y')}",
        tone=tone,
        facts=facts,
        sections=[s for s in sections if s.lines],
        week=days.get("week", []),
        footer=f"Files that could not be read: {skipped}" if skipped else "",
    )


def text(message: Message) -> str:
    """For the terminal."""
    rows = [message.title, ", ".join(message.facts)]
    for section in message.sections:
        rows += ["", section.title]
        for line in section.lines:
            head = f"{line.number}." if line.number else "-"
            rows.append(f"  {head} {line.title}" + (f" ({', '.join(line.about)})" if line.about else ""))
        if section.more:
            rows.append(f"  and {section.more} more")
    if not message.sections:
        rows += ["", "Nothing is due."]
    if message.footer:
        rows += ["", message.footer]
    return "\n".join(rows)

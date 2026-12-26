"""The day as a card. A task's button has the id `task:<done, start or tomorrow>:<file name without .md>`:
a bot that listens for these does the work with `bregma task`, and shows the card again."""

import datetime as dt
from pathlib import Path

from .. import streak, tasks, workspace
from ..chat import Button, Card, Row, Section
from ..chat.card import MAIN, PLAIN
from ..tasks.model import LIFT_DAYS, Task

NUMBERED = 5  # tasks that get a number and buttons
LINES = 15  # in one section
MARKS = {"good": "✓", "grew": "✗", "quiet": "·", "ahead": " "}


def days_of(count: int) -> str:
    return "1 day" if count == 1 else f"{count} days"


def week_block(week: list[dict]) -> list[str]:
    """The seven marks of `streak.overview` under the names of the days."""
    if not week:
        return []
    return ["Mo Tu We Th Fr Sa Su", "".join(f"{MARKS[d['how']]}  " for d in week).rstrip()]


def _due(due: dt.date, today: dt.date) -> str:
    days = (due - today).days
    if days < 0:
        return f"{days_of(-days)} overdue"
    return {0: "today", 1: "tomorrow"}.get(days, due.strftime("%a %d.%m."))


def _when(task: Task, today: dt.date) -> list[str]:
    """The last day counts. A day it was planned for is only said, also when it has passed."""
    out = [_due(dt.date.fromisoformat(task.due), today)] if task.due else []
    if task.scheduled and task.scheduled != today.isoformat() and (not task.due or task.scheduled < task.due):
        out.append(f"planned for {dt.date.fromisoformat(task.scheduled):%a %d.%m.}")
    return out


def row(task: Task, today: dt.date) -> Row:
    about = ["critical"] if task.priority == "critical" else []
    if task.project:
        about.append(task.project)
    about += _when(task, today)
    if task.status == "in-progress":
        about.append("started")
    if task.status == "waiting":
        about.append(f"waiting on {task.waiting_on}" if task.waiting_on else "waiting")
    return Row(task.title, about)


def section(title: str, found: list[Task], today: dt.date, most: int = LINES) -> Section:
    return Section(title, [row(t, today) for t in found[:most]], max(0, len(found) - most))


def _buttons(task: Task, now: str, two_dates: bool) -> list[Button]:
    stem = task.name.removesuffix(".md")
    if ":" in stem:
        return []
    out = [Button(f"task:done:{stem}", "Done", MAIN)]
    if task.status != "in-progress":
        out.append(Button(f"task:start:{stem}", "Start", PLAIN))
    # moving the day it is planned for helps only while no last day keeps it here
    if task.when and task.when <= now and (not task.due or task.due > now or not two_dates):
        out.append(Button(f"task:tomorrow:{stem}", "Tomorrow", PLAIN))
    return out


def unread(store: tasks.TaskStore) -> str:
    return f"Files that could not be read: {store.unreadable}" if store.unreadable else ""


def build(root: Path, today: dt.date | None = None) -> Card:
    settings = workspace.load(root)
    store = tasks.TaskStore(root, settings, today)
    today, every = store.today, store.open()
    count = tasks.summary(root, settings, today)
    live = [t for t in every if t.priority != "untriaged"]
    now, near = today.isoformat(), (today + dt.timedelta(days=LIFT_DAYS)).isoformat()

    pressing = [t for t in live if t.priority == "critical" or (t.when and t.when <= now)]
    # last days that are here come before plans, each by date
    last = {t.name: t.due if t.due and t.due <= now else "9999" for t in pressing}
    pressing.sort(
        key=lambda t: (t.priority != "critical", last[t.name], t.when or "9999", t.title.casefold())
    )
    first, rest = pressing[:NUMBERED], pressing[NUMBERED:]
    top = section("Now", first, today)
    for number, (line, task) in enumerate(zip(top.rows, first, strict=True), 1):
        line.number, line.buttons = number, _buttons(task, now, bool(store.names["scheduled"]))
    seen = {t.name for t in pressing}
    soon = [t for t in live if t.name not in seen and t.when and t.when <= near]
    soon.sort(key=lambda t: (t.when, t.title.casefold()))
    chosen = [t for t in live if t.name not in seen and not t.when and t.priority == "prioritized"]
    chosen.sort(key=lambda t: (t.status != "in-progress", t.title.casefold()))
    sections = [
        top,
        section("Also for today", rest, today),
        section(f"Next {LIFT_DAYS} days", soon, today),
        section("Prioritized, no date", chosen, today),
    ]
    numbers = [
        ("Open", str(count["open"])),
        ("Overdue", str(count["overdue"])),
        (f"Due in {LIFT_DAYS} days", str(count["due_soon"])),
        ("Waiting", str(count["waiting"])),
        ("To triage", str(count["untriaged"])),
    ]
    days = streak.overview(root, today)
    if days["on"] and not days["problem"]:
        numbers.append(("Streak", f"{days_of(days['streak'])}, {days['closed_this_week']} closed this week"))
    return Card(
        title=f"{settings.name}, {today.strftime('%a %d.%m.%Y')}",
        numbers=numbers,
        block=week_block(days.get("week", [])),
        sections=[s for s in sections if s.rows],
        empty="Nothing is planned or due.",
        footer=unread(store),
    )

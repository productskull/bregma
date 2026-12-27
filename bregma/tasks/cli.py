"""`bregma task`: everything the Tasks page does with a task, and search, for agents and scripts.

A thin layer over `TaskStore`, with its lock, its checks and its archive.
"""

import argparse

from . import grouping, reading, views, writing
from .filters import DUE, FOCUS
from .model import FIELDS, FINAL, PRIORITIES, STATUSES
from .terminal import safely, writes


def add_parser(subparsers) -> None:
    words = "read and change tasks from the terminal"
    task = subparsers.add_parser(
        "task",
        help=words,
        description=words,
        epilog="NAME is the file name, with or without .md. NAME@VERSION refuses the change when the file "
        "is no longer that version. Exit code: 0 done, 1 something failed, 2 wrong use, 4 a file changed.",
    )
    commands = task.add_subparsers(dest="task_command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--folder", help="the workspace; default: the one this folder is in, else the last")
    common.add_argument("--json", action="store_true", help="answer as JSON")
    dry = argparse.ArgumentParser(add_help=False)
    dry.add_argument("--dry-run", action="store_true", help="only show what would change")

    def command(name: str, func, words: str, *parents) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=words, description=words, parents=[common, *parents])
        sub.set_defaults(func=safely(func) if func.__module__ == reading.__name__ else writes(func))
        return sub

    lists = command("list", reading.list_, "open tasks, by the day they come up")
    lists.add_argument("--focus", choices=FOCUS)
    lists.add_argument("--status", action="append", choices=STATUSES, default=[])
    lists.add_argument("--priority", action="append", choices=PRIORITIES, default=[], help="as shown")
    lists.add_argument("--project", action="append", default=[], help='"" for none')
    lists.add_argument("--person", action="append", default=[], help='"" for no one')
    lists.add_argument("--due", action="append", choices=DUE, default=[])
    lists.add_argument("--tag", action="append", type=str.lower, default=[], help='"" for none')
    lists.add_argument("--days", type=_count, default=7, help="how far back for --status done or dropped")
    lists.add_argument("--count", action="store_true", help="only the number")

    find = command("find", reading.find, "tasks that hold every word: title, fields, note")
    find.add_argument("words", nargs="+", help="put a phrase in quotes")
    find.add_argument("--archive", action="store_true", help="finished tasks too")

    command("show", reading.show_, "fields, note and version").add_argument(
        "names", nargs="+", metavar="NAME"
    )

    past = command("history", reading.history, "what changed when, from git")
    past.add_argument("name", metavar="NAME")
    past.add_argument("-n", type=_count, default=20, help="how many steps, default 20")

    add = command("add", writing.add, "a new task", dry)
    add.add_argument("title")
    add.add_argument("--priority", choices=PRIORITIES, default="untriaged", help="default: untriaged")
    add.add_argument("--status", choices=[s for s in STATUSES if s not in FINAL], default="open")
    for option in ("scheduled", "due", "project", "assignee", "waiting-on"):
        add.add_argument(f"--{option}", default="")
    add.add_argument("--tag", action="append", default=[])
    add.add_argument("--name", help="a fixed file name; refused when it exists, also in the archive")
    add.add_argument("--note", default="", help="- reads it from standard input")

    change = command("set", writing.set_, "change fields of one or more tasks", dry)
    change.add_argument("words", nargs="+", metavar="NAME... FIELD=VALUE...", help=", ".join(FIELDS))

    for name, words in (("tag", "put a tag on tasks"), ("untag", "take a tag off these tasks")):
        sub = command(name, writing.tag, words, dry)
        sub.add_argument("tag", metavar="TAG", help="several with commas between them")
        sub.add_argument("names", nargs="+", metavar="NAME")

    command("tags", reading.tags, "the tags in use, how many open tasks have them, and their views")

    clear = command("clear-tag", grouping.clear, "take a tag off every task and remove its views", dry)
    clear.add_argument("tags", nargs="+", metavar="TAG", help="groom also clears groom/calls")

    command("views", reading.views_, "the views of the Tasks page")
    view = command("view", grouping.view, "make a view on the Tasks page")
    view.add_argument("title", metavar="NAME")
    for option, choices in (("status", STATUSES), ("priority", PRIORITIES), ("due", DUE)):
        view.add_argument(f"--{option}", action="append", choices=choices, default=[])
    for option in ("tag", "project", "person"):
        view.add_argument(f"--{option}", action="append", default=[])
    view.add_argument("--focus", choices=views.FOCUS[1:])
    for option, choices in views.CHOICES.items():
        view.add_argument(f"--{option}", choices=choices)
    view.add_argument("--replace", action="store_true", help="change the view that has this name")
    view.add_argument("--remove", action="store_true", help="remove it; the tasks stay as they are")

    edit = command("edit", writing.edit, "replace one exact passage of the note")
    edit.add_argument("name", metavar="NAME")
    edit.add_argument("--old", required=True, help="must be in the note once; - reads standard input")
    edit.add_argument("--new", required=True, help="- reads standard input")

    note = command("note", writing.note, "add to the end of the note, with today's date")
    note.add_argument("name", metavar="NAME")
    note.add_argument("text", help="- reads standard input")

    check = command("check", writing.check, "tick a checkbox in the note")
    check.add_argument("name", metavar="NAME")
    check.add_argument("text", help="its text, or a part that only it has")
    check.add_argument("--off", action="store_true", help="untick it")

    for name, words in (
        ("done", "finish tasks: they go to the archive"),
        ("drop", "give tasks up: they go to the archive as dropped"),
        ("reopen", "bring finished tasks back"),
    ):
        sub = command(name, writing.status, words, dry)
        sub.add_argument("names", nargs="+", metavar="NAME")
        if name == "drop":
            sub.add_argument("--why", default="", help="added to the note")

    merge = command("merge", writing.merge, "add the note to another task, and archive this one as dropped")
    merge.add_argument("name", metavar="NAME")
    merge.add_argument("--into", required=True, metavar="NAME")

    command("undo", writing.undo, "take a change back, within 7 days").add_argument("id")
    command("link", reading.link, "the address of a task on the Tasks page").add_argument(
        "name", metavar="NAME"
    )


def _count(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number

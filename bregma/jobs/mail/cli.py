"""`bregma mail run`, `replay` and `explain`."""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from ... import store as files
from ... import workspace
from . import Stop
from .decisions import Decisions
from .settings import load


def add_parser(subparsers) -> None:
    words = "turn fetched mails into untriaged tasks"
    mail = subparsers.add_parser("mail", help=words, description=words)
    commands = mail.add_subparsers(dest="mail_command", required=True)

    run = commands.add_parser("run", help="handle what is new")
    run.add_argument("folder", nargs="?", help="the workspace; default: the last one")
    run.add_argument("--json", action="store_true", help="print one JSON object")
    run.add_argument("--limit", type=_count, help="handle at most this many mails")
    run.set_defaults(func=_safely(_run))

    replay = commands.add_parser("replay", help="try it on old mails, in a new folder")
    replay.add_argument("folder", nargs="?", help="the workspace; default: the last one")
    replay.add_argument("--since", type=dt.date.fromisoformat, required=True, metavar="DATE")
    replay.add_argument("--until", type=dt.date.fromisoformat, metavar="DATE")
    replay.add_argument("--out", required=True, metavar="DIR", help="new, outside the workspace")
    replay.set_defaults(func=_safely(_replay))

    explain = commands.add_parser("explain", help="show why a mail was handled as it was")
    explain.add_argument("words", nargs="+", help="[folder] then a task name or words")
    explain.set_defaults(func=_safely(_explain))


def _count(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def _safely(command):
    def func(args) -> int:
        try:
            return command(args)
        except (Stop, files.Damaged, OSError) as err:
            print(f"bregma: {err}", file=sys.stderr)
            return 1

    return func


def _folder(given: str | None) -> Path:
    path = Path(given).expanduser() if given is not None else files.last_workspace()
    if path is None or not path.is_dir():
        raise Stop("No workspace folder. Give one: bregma mail run <folder>")
    return path.resolve()


def _run(args) -> int:
    from ...tasks import TaskStore
    from .model import Model
    from .run import Run, only_one

    root = _folder(args.folder)
    config = load(root)
    settings = workspace.load(root)
    with only_one(root):
        run = Run(config, TaskStore(root, settings), Model(config.model, config.effort))
        stopped = ""
        try:
            run.go(limit=args.limit)
        except Stop as err:
            stopped = str(err)
        # what was done before a stop is still told, so it is not lost
        if args.json:
            print(json.dumps(run.out, ensure_ascii=False))
        elif run.records or run.out["needs_person"] or not stopped:
            _say(run.out)
    if stopped:
        raise Stop(stopped)
    return 3 if run.out["failed"] else 0


def _plain(text) -> str:
    """Outside text for a terminal: no control sequences."""
    return "".join(c if c.isprintable() else " " for c in str(text))


def _say(out: dict) -> None:
    print(
        f"{len(out['created'])} new tasks, {len(out['news'])} with news, {out['informational']} for "
        f"information, {out['same']} repeats, {out['none']} without use, "
        f"{sum(out['left_out'].values())} left out, {out['failed']} failed."
    )
    for entry in out["created"]:
        print(f"  new: {_plain(entry['title'])}")
    for entry in out["security"]:
        print(_plain(f"  security notice: {entry['subject']} ({entry['from']})"))
    for entry in out["needs_person"]:
        print(_plain(f"  needs you: {entry['subject']} ({entry['why']})"))


def _replay(args) -> int:
    from .replay import replay

    print(replay(_folder(args.folder), args.out, args.since, args.until))
    return 0


def _explain(args) -> int:
    words = list(args.words)
    given = words.pop(0) if len(words) > 1 and Path(words[0]).expanduser().is_dir() else None
    config = load(_folder(given))
    wanted = [w.casefold() for w in words]
    found = 0
    for line in Decisions(config.decisions).lines:
        keys = ("task", "title", "subject", "from", "message_id")
        text = " ".join(str(line.get(k, "")) for k in keys).casefold()
        if not all(w in text for w in wanted):
            continue
        found += 1
        print(_plain(f"{line.get('at', '')}  {line['outcome']}  {line.get('subject', '')}"))
        for label, key in (
            ("from", "from"),
            ("task", "task"),
            ("reason", "reason"),
            ("due", "due"),
            ("words", "due_quote"),
            ("candidates", "candidates"),
            ("model", "model"),
        ):
            value = line.get(key)
            if value:
                print(_plain(f"  {label}: {', '.join(value) if isinstance(value, list) else value}"))
    if not found:
        print("No decision fits.")
    return 0 if found else 1

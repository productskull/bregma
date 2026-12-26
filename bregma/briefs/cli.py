"""`bregma brief today`, `NAME...`, `show NAME` and `list`."""

import argparse
import sys

from .. import store as disk
from .. import workspace
from ..tasks import TaskError, TaskStore, more, terminal
from ..tasks.show import plain
from . import BriefError, keep, show

WORDS = "short briefs for tasks: where it stands and what to do first"


def add_parser(subparsers) -> None:
    brief = subparsers.add_parser(
        "brief",
        help=WORDS,
        description=WORDS,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="bregma brief today       look at every task in the Today view, and brief those that need it\n"
        "bregma brief NAME...     brief these tasks\n"
        "bregma brief show NAME   read a brief\n"
        "bregma brief list        what was decided for each task\n\n"
        "Exit code: 0 done, 1 nothing could be done, 3 a task failed.",
    )
    brief.add_argument("words", nargs="+", metavar="today | show NAME | list | NAME")
    brief.add_argument("--folder", help="the workspace; default: the one this folder is in, else the last")
    brief.add_argument("--again", action="store_true", help="also tasks where nothing has changed")
    brief.add_argument("--dry-run", action="store_true", help="only show what would be read")
    brief.add_argument("--json", action="store_true", help="answer as JSON")
    brief.set_defaults(func=_safely)


def _safely(args) -> int:
    try:
        root = terminal.folder(args.folder)
        first, rest = args.words[0], args.words[1:]
        if first == "show" and rest:
            return _show(args, root, rest)
        if first == "list" and not rest:
            return _list(args, root)
        return _run(args, root, None if first == "today" and not rest else args.words)
    except (terminal.Stop, BriefError, TaskError, disk.Damaged, OSError) as err:
        if args.json:
            terminal.print_json({"error": str(err)})
        else:
            print(f"bregma: {plain(str(err))}", file=sys.stderr)
        return 1


def _names(store: TaskStore, given: list[str]) -> list[str]:
    tasks = [store.get(more.resolve(store, name)[0]) for name in given]
    if closed := next((t for t in tasks if t.closed), None):
        raise BriefError(f"{closed.name} is finished.")
    return list(dict.fromkeys(t.name for t in tasks))


def _run(args, root, given: list[str] | None) -> int:
    from .run import FAILED, Run

    def said(name: str, verdict: str, words: str) -> None:
        if not args.json:
            print(plain(f"{verdict:<7}{name}{f'  ({words})' if words else ''}"), flush=True)

    run = Run(root, said=said)
    names = run.in_today() if given is None else _names(run.store, given)
    if args.dry_run:
        plan = run.plan(names, args.again or given is not None)
        rows = [{"name": m.task.name, "needed": n, "reads": [p.name for p in m.parts],
                 "left_out": m.left_out, "characters": len(m.text)} for m, n in plan]  # fmt: skip
        if args.json:
            terminal.print_json({"tasks": rows})
        for row in [] if args.json else rows:
            what = f"reads {', '.join(row['reads'])}" if row["needed"] else "nothing has changed"
            print(plain(f"{row['name']}: {what}"))
        return 0
    if not names:
        verdicts = {}
        if not args.json:
            print("Nothing is in Today.")
    else:
        verdicts = run.go(names, again=args.again or given is not None, wanted=given is not None)
    if args.json:
        terminal.print_json({"verdicts": verdicts})
    elif given is not None:
        for name in names:
            if verdicts.get(name) not in (None, FAILED):
                print("\n" + plain(show.text(keep.load(root, name))))
    return 3 if FAILED in verdicts.values() else 0


def _show(args, root, given: list[str]) -> int:
    store = TaskStore(root, workspace.load(root))
    found = [show.one(root, store, name) for name in _names(store, given)]
    if args.json:
        terminal.print_json({"briefs": found})
        return 0
    for one in found:
        print(
            plain(
                f"{one['name']}{'' if one['fresh'] or not one['brief'] else '  (older than the last change)'}"
            )
        )
        print(plain(show.text(one["brief"])) if one["brief"] else "No brief yet.")
    return 0


def _list(args, root) -> int:
    store = TaskStore(root, workspace.load(root))
    rows = [(t.name, b) for t in store.open() if (b := keep.load(root, t.name))]
    if args.json:
        terminal.print_json(
            {"briefs": [{"name": n, **{k: b[k] for k in ("verdict", "why", "at")}} for n, b in rows]}
        )
    else:
        print("\n".join(plain(f"{b['verdict']:<7}{n}  ({b['why']})") for n, b in rows) or "No briefs yet.")
    return 0

"""`bregma streak`: how the days went, and the look a job does."""

import datetime as dt
import json
import sys

from .. import store
from ..tasks.terminal import FAILED, Stop, folder
from .count import AHEAD, GOOD, GREW, QUIET, overview
from .record import look
from .settings import load

MARKS = {GOOD: "+", GREW: "x", QUIET: ".", AHEAD: " "}


def add_parser(subparsers) -> None:
    words = "how many days in a row something was closed and the open tasks did not grow"
    parser = subparsers.add_parser("streak", help=words, description=words)
    parser.add_argument("folder", nargs="?", help="default: the one this folder is in, else the last")
    parser.add_argument("--look", action="store_true", help="write down how many tasks are open, for a job")
    parser.add_argument(
        "--neutral",
        action="store_true",
        help="with --look: tasks that are new since the last look are not growth",
    )
    parser.add_argument("--json", action="store_true", help="answer as JSON")
    parser.set_defaults(func=_run)


def _run(args) -> int:
    try:
        root = folder(args.folder)
        if not load(root).on:
            raise Stop("The streak is off for this workspace (streak.on in the settings).", FAILED)
        if args.neutral and not args.look:
            raise Stop("--neutral goes with --look.")
        if args.look:
            look(root, dt.date.today(), args.neutral)
        now = overview(root)
        if now["problem"]:
            raise Stop(now["problem"], FAILED)
    except (Stop, store.Damaged, OSError) as err:
        print(f"bregma: {err}", file=sys.stderr)
        return getattr(err, "code", FAILED)
    if args.json:
        print(json.dumps(now, indent=2))
    elif not args.look:
        days = "day" if now["streak"] == 1 else "days"
        print(f"Streak: {now['streak']} {days}. Closed this week: {now['closed_this_week']}.")
        print("Mo Tu We Th Fr Sa Su")
        print("  ".join(MARKS[d["how"]] for d in now["week"]).rstrip())
    return 0

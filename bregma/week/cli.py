"""`bregma week`: the outcomes of this week and how far their tasks are."""

import datetime as dt
import sys

from .. import store
from ..tasks import terminal
from ..tasks.show import plain
from .plan import read, words

ABOUT = "the outcomes of this week, and how far their tasks are"


def add_parser(subparsers) -> None:
    week = subparsers.add_parser("week", help=ABOUT, description=ABOUT)
    week.add_argument(
        "folder", nargs="?", help="the workspace; default: the one this folder is in, else the last"
    )
    week.add_argument("--last", action="store_true", help="the week before")
    week.add_argument("--json", action="store_true", help="answer as JSON")
    week.set_defaults(func=_run)


def _run(args) -> int:
    try:
        day = dt.date.today() - dt.timedelta(days=7 if args.last else 0)
        found = read(terminal.folder(args.folder), day)
    except (terminal.Stop, store.Damaged, OSError) as err:
        print(f"bregma: {plain(str(err))}", file=sys.stderr)
        return 1
    if args.json:
        terminal.print_json(found)
        return 0
    print(found["week"] + ("" if found["outcomes"] else ": no outcomes"))
    for one in found["outcomes"]:
        goal = f"  (goal: {one['goal']})" if one["goal"] else ""
        print(plain(f"[{'x' if one['done'] else ' '}] {one['text']}{goal}: {words(one)}"))
        for task in one["tasks"]:
            print(plain(f"      {task['name']}  {task['title']}  ({task['status']})"))
        if one["gone"]:
            print(f"      {one['gone']} named here cannot be found")
    return 0

"""`bregma now` and `bregma changes`: for an agent that works beside the person. They only read."""

import argparse
import datetime as dt
import re

from .. import workspace
from ..tasks.terminal import folder, print_json, safely
from . import hook, log, show, windows

AGO = re.compile(r"(\d{1,4})([mhd])")
UNITS = {"m": "minutes", "h": "hours", "d": "days"}


def add_parser(subparsers) -> None:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--folder", help="the workspace; default: the one this folder is in, else the last")
    common.add_argument("--json", action="store_true", help="answer as JSON")

    words = "what the person has open on the page"
    now = subparsers.add_parser("now", help=words, description=words, parents=[common])
    now.add_argument(
        "--hook", action="store_true", help="one line for a hook of Claude Code, see docs/NOW.md"
    )
    now.add_argument(
        "--as", dest="called", default="bregma", metavar="COMMAND", help="how the line names Bregma's command"
    )
    now.set_defaults(func=_now)

    words = "what was changed on the page, by commands and by the sync"
    changes = subparsers.add_parser("changes", help=words, description=words, parents=[common])
    changes.add_argument(
        "--since", type=_since, default="1d", help="30m, 2h, 3d, 14:30 or a full time; default 1d"
    )
    changes.add_argument("--by", choices=log.HOW, help="only those made this way")
    changes.set_defaults(func=safely(_changes))


def _since(text: str) -> dt.datetime:
    now = windows.now()
    if match := AGO.fullmatch(text):
        return now - dt.timedelta(**{UNITS[match[2]]: int(match[1])})
    try:
        if "-" not in text:
            at = dt.datetime.combine(now.date(), dt.time.fromisoformat(text)).astimezone()
            return at if at <= now else at - dt.timedelta(days=1)
        return dt.datetime.fromisoformat(text).astimezone()
    except ValueError as err:
        raise argparse.ArgumentTypeError("give 30m, 2h, 3d, 14:30 or a full time") from err


def _now(args) -> int:
    return hook.run(args) if args.hook else safely(_shown)(args)


def _shown(args) -> int:
    root = folder(args.folder)
    found = windows.read(root)
    if args.json:
        print_json({"windows": found})
    else:
        print(show.now(root, workspace.load(root), found))
    return 0


def _changes(args) -> int:
    found = log.read(folder(args.folder), args.since, args.by)
    if args.json:
        print_json({"changes": found})
    else:
        print("\n".join(show.change(one) for one in found) or "Nothing was changed.")
    return 0

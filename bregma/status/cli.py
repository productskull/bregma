"""`bregma status check`."""

import datetime as dt
import sys
from pathlib import Path

from .. import store
from .check import check
from .settings import Stop, load
from .watch import cut


def add_parser(subparsers) -> None:
    words = "watch jobs, sign-ins and models on this machine"
    status = subparsers.add_parser("status", help=words, description=words)
    commands = status.add_subparsers(dest="status_command", required=True)
    words = "look once, and write or tell only when something changed"
    run = commands.add_parser("check", help=words, description=words)
    run.add_argument("folder", help="the workspace")
    run.add_argument("--machine", required=True, help="its name under status in the settings")
    run.set_defaults(func=_check)


def _check(args) -> int:
    root = Path(args.folder).expanduser()
    try:
        if not root.is_dir():
            raise Stop(f"{root} is not a folder.")
        root = root.resolve()
        found, written, trouble = check(root, load(root, args.machine), dt.datetime.now())
    except (Stop, store.Damaged, OSError) as err:
        print(f"bregma: {err}", file=sys.stderr)
        return 1
    count = f"{len(found) or 'No'} problem{'' if len(found) == 1 else 's'}"
    print(f"{count}{', report written' if written else ''}.")
    for one in found:
        print(f"  {cut(one['text'])}{': ' + cut(one['note']) if one['note'] else ''}")
    if trouble:
        print(f"bregma: {trouble}", file=sys.stderr)
        return 1
    return 0

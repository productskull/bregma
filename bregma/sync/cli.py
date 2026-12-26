"""`bregma sync FOLDER`: one sync, for changes made by a command. It never answers a question."""

import json
import sys

from .. import workspace
from ..tasks.terminal import FAILED, Stop, folder
from .git import SyncProblem
from .run import sync

OPEN = 3  # exit code while a question waits for the person


def add_parser(subparsers) -> None:
    words = "send and take in changes of a workspace that has a copy elsewhere"
    parser = subparsers.add_parser("sync", help=words, description=words)
    parser.add_argument("folder", nargs="?", help="default: the one this folder is in, else the last")
    parser.add_argument("--json", action="store_true", help="answer as JSON")
    parser.set_defaults(func=_run)


def _run(args) -> int:
    problem, questions, code = None, [], 0
    try:
        root = folder(args.folder)
        if not workspace.load(root).sync:
            raise Stop("Syncing is off for this workspace (sync.git in the settings).", FAILED)
        questions = sync(root)
        code = OPEN if questions else 0
    except Stop as err:
        problem, code = {"code": "off", "message": str(err), "files": []}, err.code
    except SyncProblem as err:
        problem, code = {"code": err.code, "message": err.message, "files": err.files}, FAILED
    if args.json:
        print(json.dumps({"problem": problem, "questions": questions}, indent=2, ensure_ascii=False))
    elif problem:
        print(
            "\n".join([f"bregma: {problem['message']}", *(f"  {f}" for f in problem["files"])]),
            file=sys.stderr,
        )
    elif questions:
        print("Nothing was sent: both copies changed the same thing. The person answers on the Tasks page.")
        for q in questions:
            print(f"  {q['title']} ({q['name']}), {q['field']}: here {q['here']!r}, there {q['there']!r}")
    else:
        print("Both copies are the same.")
    return code

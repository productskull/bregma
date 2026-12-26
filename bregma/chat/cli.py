"""`bregma card`: a card from any other program, in the look of the workspace.

It reads the card as JSON from standard input and prints what the chat gets. It sends nothing.
"""

import json
import sys

from .. import store, workspace
from ..tasks.show import plain
from ..tasks.terminal import FAILED, Stop, folder
from . import CHATS, Wrong, colours, from_json, render
from .card import words as as_text


def add_parser(subparsers) -> None:
    words = "a card from another program in the look of the workspace, for Discord or Slack"
    parser = subparsers.add_parser("card", help=words, description=words)
    parser.add_argument("folder", nargs="?", help="default: the one this folder is in, else the last")
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--payload", choices=CHATS, help="what that chat gets; without it: as text")
    how.add_argument("--colours", action="store_true", help="only print the colours, for a chart")
    parser.add_argument("--buttons", action="store_true", help="with the buttons, for a bot that listens")
    parser.set_defaults(func=_run)


def _run(args) -> int:
    try:
        settings = workspace.load(folder(args.folder))
        if args.colours:
            print(json.dumps(colours(settings), indent=2))
            return 0
        card = from_json(store.loads(sys.stdin.buffer.read()))
        if args.payload:
            made = render(args.payload, card, settings, args.buttons)
            print(json.dumps(made, indent=2, ensure_ascii=False))
        else:
            print(plain(as_text(card)))
    except Wrong as err:
        print(f"bregma: {err}", file=sys.stderr)
        return FAILED
    except ValueError as err:
        print(f"bregma: That is not JSON: {err}", file=sys.stderr)
        return FAILED
    except (Stop, OSError) as err:
        print(f"bregma: {err}", file=sys.stderr)
        return getattr(err, "code", FAILED)
    return 0

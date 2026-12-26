"""`bregma summary`: the day or the last week in short, shown here or sent to the chat of the workspace."""

import json
import sys

from .. import store, streak, workspace
from ..chat import CHATS, colours, render, settings
from ..chat.card import words as as_text
from ..tasks.show import plain
from ..tasks.terminal import FAILED, Stop, folder
from . import day, week


def add_parser(subparsers) -> None:
    words = "the day in a short message, here or in Discord or Slack"
    parser = subparsers.add_parser("summary", help=words, description=words)
    parser.add_argument("folder", nargs="?", help="default: the one this folder is in, else the last")
    parser.add_argument("--week", action="store_true", help="the week that ended last Sunday, not today")
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--send", action="store_true", help="send it to the chat in the settings")
    how.add_argument("--payload", choices=CHATS, help="print what that chat would get, send nothing")
    how.add_argument(
        "--data", action="store_true", help="print the colours and the last 100 days, for a chart"
    )
    parser.add_argument("--buttons", action="store_true", help="with --payload: for a bot that listens")
    parser.add_argument("--image", default="", metavar="NAME", help="with --payload: a picture sent along")
    parser.set_defaults(func=_run)


def _run(args) -> int:
    try:
        root = folder(args.folder)
        look = workspace.load(root)
        if args.data:
            print(json.dumps({"colours": colours(look), "days": streak.history(root)}, indent=2))
            return 0
        card = (week if args.week else day).build(root)
        if args.send:
            from ..chat import send  # the only part that can reach the network

            chat = settings.load(root)
            send.send(root, chat, card)
            print(f"Sent to {chat.kind.capitalize()}.")
        elif args.payload:
            card.image = args.image
            print(json.dumps(render(args.payload, card, look, args.buttons), indent=2, ensure_ascii=False))
        else:
            print(plain(as_text(card)))
    except (Stop, settings.Stop, store.Damaged, OSError) as err:
        print(f"bregma: {err}", file=sys.stderr)
        return getattr(err, "code", FAILED)
    return 0

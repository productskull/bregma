"""`bregma summary`: the day in a short message, shown here or sent to the chat of the workspace."""

import json
import sys

from .. import store
from ..tasks.show import plain
from ..tasks.terminal import FAILED, folder
from ..tasks.terminal import Stop as Wrong
from . import settings
from .message import build, text


def add_parser(subparsers) -> None:
    words = "the day in a short message, here or in Discord or Slack"
    parser = subparsers.add_parser("summary", help=words, description=words)
    parser.add_argument("folder", nargs="?", help="default: the one this folder is in, else the last")
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--send", action="store_true", help="send it to the chat in the settings")
    how.add_argument("--payload", choices=settings.CHATS, help="print what that chat would get, send nothing")
    parser.set_defaults(func=_run)


def _run(args) -> int:
    from . import send  # the only part that can reach the network

    try:
        root = folder(args.folder)
        message = build(root)
        if args.send:
            chat = settings.load(root)
            send.send(root, chat, message)
            print(f"Sent to {chat.kind.capitalize()}.")
        elif args.payload:
            try:
                chat = settings.load(root)
                buttons = chat.buttons and chat.kind == args.payload
            except settings.Stop:
                buttons = False
            print(json.dumps(send.PAYLOADS[args.payload](message, buttons), indent=2, ensure_ascii=False))
        else:
            print(plain(text(message)))
    except (Wrong, settings.Stop, store.Damaged, OSError) as err:
        print(f"bregma: {err}", file=sys.stderr)
        return getattr(err, "code", FAILED)
    return 0

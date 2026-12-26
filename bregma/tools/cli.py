"""`bregma tool`: list, new, try, allow, run and show."""

import os
import sys

from .. import store, workspace
from ..chat import from_json, settings
from ..chat.card import words as as_text
from ..tasks.show import plain
from ..tasks.terminal import FAILED, Stop, folder, print_json
from . import ToolError, describe, scaffold
from . import run as runs

NOT_ALLOWED = 5


def add_parser(subparsers) -> None:
    words = "own tools of the workspace"
    parser = subparsers.add_parser("tool", help=words, description=words)
    commands = parser.add_subparsers(dest="tool_command", required=True)

    def add(name: str, words: str, func, tool: bool = True):
        sub = commands.add_parser(name, help=words, description=words)
        if tool:
            sub.add_argument("id", help="the name of its folder")
        sub.add_argument("--folder", help="the workspace; default: the one this folder is in, else the last")
        sub.set_defaults(func=_safely(func))
        return sub

    add("list", "all tools and what state they are in", _list, tool=False).add_argument(
        "--json", action="store_true"
    )
    new = add("new", "a new tool that already works, to be changed", _new)
    new.add_argument("--name", required=True, help="what it is called on Home")
    new.add_argument("--about", required=True, help="one sentence: what it does")
    new.add_argument("--no-script", action="store_true", help="a skill fills its card")
    new.add_argument("--page", action="store_true", help="with a page of its own, not only a card")
    for name, words, func in (
        ("try", "run it and print the card; nothing is kept or sent", _try),
        ("run", "run it, keep the card for Home", _run),
    ):
        sub = add(name, words, func)
        sub.add_argument("inputs", nargs="*", metavar="INPUT=VALUE")
    sub.add_argument("--send", action="store_true", help="also send the card to the chat in the settings")
    sub.add_argument("--still", action="store_true", help="with --send: as a still image (Discord)")
    sub.add_argument("--stdin", action="store_true", help="the inputs come as JSON from standard input")
    add("allow", "say yes to running it as it is now", _allow)
    show = add("show", "keep a card from standard input as its result, for a skill", _show)
    show.add_argument("--send", action="store_true", help="also send it to the chat in the settings")
    show.add_argument("--still", action="store_true", help="with --send: as a still image (Discord)")


def _safely(command):
    def func(args) -> int:
        try:
            return command(args, folder(args.folder)) or 0
        except (Stop, settings.Stop, ToolError, store.Damaged, OSError) as err:
            print(f"bregma: {plain(str(err))}", file=sys.stderr)
            return NOT_ALLOWED if isinstance(err, runs.NotAllowed) else getattr(err, "code", FAILED)

    return func


def _list(args, root) -> None:
    rows = [runs.about(root, tool) for tool in describe.every(root)]
    if args.json:
        print_json({"tools": rows})
    for row in [] if args.json else rows:
        print(plain(f"{row['id']} ({row['state']}): {row['problem'] or row['about']}"))
    if not rows and not args.json:
        print("No tools yet. Make one with: bregma tool new ID --name NAME --about SENTENCE")


def _new(args, root) -> None:
    made = scaffold.new(root, args.id, args.name, args.about, not args.no_script, args.page)
    print(f"Made {made.relative_to(root)}. Change it, then: bregma tool try {args.id}")


def _given(args) -> dict:
    if getattr(args, "stdin", False):
        try:
            data = store.loads(sys.stdin.buffer.read(runs.MAX_OUT))
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise ToolError("The inputs must be a JSON object.")
        return data
    out = {}
    for one in args.inputs:
        key, found, text = one.partition("=")
        if not found:
            raise ToolError(f"{one[:40]} is not INPUT=VALUE.")
        out[key] = text
    return out


def _print(card: dict) -> None:
    print(plain(as_text(from_json(card))))


def _try(args, root) -> None:
    _print(runs.start(root, describe.get(root, args.id), _given(args), unchecked=True))


def _run(args, root) -> None:
    tool, given = describe.get(root, args.id), _given(args)
    describe.values(tool, given)  # a typing mistake is no failed run
    fd = runs.lock(root, tool.id)
    if fd is None:
        raise ToolError(f"{tool.name} is running already.")
    try:
        try:
            card = runs.start(root, tool, given)
        except runs.NotAllowed:
            raise
        except ToolError as err:
            runs.keep(root, tool, None, str(err))
            raise
        runs.keep(root, tool, card)
    finally:
        os.close(fd)
    _print(card)
    _send(args, root, card)


def _show(args, root) -> None:
    tool = describe.get(root, args.id)
    if tool.problem:
        raise ToolError(tool.problem)
    card = runs.card(sys.stdin.buffer.read(runs.MAX_OUT + 1))
    runs.keep(root, tool, card)
    print(f"{tool.name} shows it now.")
    _send(args, root, card)


def _send(args, root, card: dict) -> None:
    if args.send:
        from ..chat import send  # the only part that can reach the network

        chat = settings.load(root)
        picture = None
        if args.still:
            from ..chat import still
            from ..kit import NoKit

            try:
                picture = still.make(card, workspace.load(root))
            except (still.NoStill, NoKit) as err:
                raise ToolError(str(err)) from None
        send.send(root, chat, from_json(card), picture)
        print(f"Sent to {chat.kind.capitalize()}.")


def _allow(args, root) -> None:
    tool = describe.get(root, args.id)
    if tool.problem:
        raise ToolError(tool.problem)
    seen = describe.mark(tool)
    print(plain(f"{tool.name} runs: {' '.join(tool.run) or 'only a page'}"))
    print(plain(f"Files: {', '.join(describe.files(tool))}"))
    runs.allow(root, tool, seen)
    print("Allowed until one of these files changes.")

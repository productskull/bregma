"""`bregma wiki run`, `add`, `feed` and `undo`."""

import argparse
import sys
from pathlib import Path

from .. import store
from ..tasks import terminal
from . import Stop, WikiError, feed, sources
from .place import Place, shown

WHICH = "the workspace; default: the one this folder is in, else the last"
MARK = {"added": "+", "removed": "-"}


def add_parser(subparsers) -> None:
    words = "turn what is in the inbox into pages"
    wiki = subparsers.add_parser("wiki", help=words, description=words)
    commands = wiki.add_subparsers(dest="wiki_command", required=True)

    run = commands.add_parser("run", help="process what waits")
    run.add_argument("folder", nargs="?", help=WHICH)
    run.add_argument("--limit", type=_count, metavar="N", help="at most this many sources")
    run.add_argument("--again", action="store_true", help="also those that failed before")
    run.set_defaults(func=_safely(_run))

    add = commands.add_parser("add", help="put a file, or text from standard input, into the inbox")
    add.add_argument("paths", nargs="*", metavar="[folder] [file]")
    for name in ("title", "from", "date", "link"):
        add.add_argument(f"--{name}", dest=f"about_{name}", default="")
    add.set_defaults(func=_safely(_add))

    show = commands.add_parser("feed", help="what was processed last")
    show.add_argument("folder", nargs="?", help=WHICH)
    show.add_argument("-n", type=_count, default=5, help="how many, default 5")
    show.set_defaults(func=_safely(_feed))

    undo = commands.add_parser("undo", help="take a change back, or all of an entry")
    undo.add_argument("words", nargs="+", metavar="[folder] ENTRY [CHANGE]")
    undo.set_defaults(func=_safely(_undo))


def _count(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def _safely(command):
    def func(args) -> int:
        try:
            return command(args)
        except (WikiError, store.Damaged, OSError) as err:
            print(f"bregma: {err}", file=sys.stderr)
            return 1

    return func


def _place(given: str | None) -> Place:
    try:
        path = terminal.folder(given)  # the one this folder is in comes before the last one opened
    except terminal.Stop as err:
        raise Stop(str(err)) from None
    place = Place(path)
    place.ready()
    return place


def _plain(text: str) -> str:
    """Outside text for a terminal: no control sequences."""
    return "".join(c if c.isprintable() else " " for c in text)


def _run(args) -> int:
    from .run import Run

    entries = Run(_place(args.folder)).go(args.limit, args.again)
    for entry in entries:
        _say(entry)
    if not entries:
        print("Nothing to process.")
    return 3 if any(e["state"] == "failed" for e in entries) else 0


def _say(entry: dict) -> None:
    source = entry["source"]
    about = ", ".join(x for x in (source["from"], shown(source["date"])) if x)
    print(_plain(f"{entry['id']}  {source['title']}{f' ({about})' if about else ''}"))
    if entry["state"] == "failed":
        print(_plain(f"  failed: {entry['why']}"))
    if entry["state"] == "repeat":
        print("  the same as an earlier source, nothing to do")
    if entry["summary"]:
        print(_plain(f"  {entry['summary']}"))
    for change in entry["changes"]:
        words = change["old"] if change["kind"] == "removed" else change["new"]
        mark = MARK.get(change["kind"], "~")
        undone = " (undone)" if change["undone"] else ""
        print(_plain(f"  {change['id']:>3} {mark} {change['page']}: {words}{undone}"))
    for one in entry["not_taken"]:
        print(_plain(f"  not taken: {one['page']}: {one['line'] or 'the page'} ({one['why']})"))
    for one in entry["conflicts"]:
        if not one["settled"]:
            print(_plain(f"  needs you: {one['text']}"))
    for one in entry.get("gone", []):
        if one["state"] == "open":
            print(_plain(f"  no longer in the document: {one['page']}: {one['line']}"))


def _add(args) -> int:
    paths = list(args.paths)
    folder = paths.pop(0) if paths and Path(paths[0]).expanduser().is_dir() else None
    if len(paths) > 1:
        raise Stop("One file at a time.")
    place = _place(folder)
    about = {name: getattr(args, f"about_{name}") for name in ("title", "from", "date", "link")}
    if not paths:
        made = sources.add(place, sys.stdin.read(), **about)
    else:
        path = Path(paths[0]).expanduser()
        data = path.read_bytes()
        if any(about.values()):
            if path.suffix.lower() not in (".md", ".markdown", ".txt"):
                raise Stop("A title, date and so on can only be added to a Markdown or text file.")
            known, text = sources.about(data)
            made = sources.add(place, text, **known | {k: v for k, v in about.items() if v})
        else:
            made = sources.put(place.inbox, place, path.name, data)
    print(f"In the inbox: {made.name}")
    return 0


def _feed(args) -> int:
    for entry in feed.every(_place(args.folder))[: args.n]:
        _say(entry)
    return 0


def _undo(args) -> int:
    words = list(args.words)
    folder = words.pop(0) if not feed.ENTRY.fullmatch(words[0]) else None
    if not words or len(words) > 2 or (len(words) == 2 and not words[1].isdigit()):
        raise Stop("Give the entry, and the number of a change if it is only one.")
    place = _place(folder)
    with store.lock(place.root):
        _say(feed.undo(place, words[0], int(words[1]) if len(words) == 2 else None))
    return 0

"""`bregma task list`, `find`, `show`, `history` and `link`."""

import sys

from .. import store as disk
from . import more, show
from .filters import Filters, matches
from .model import FINAL
from .terminal import FAILED, Stop, each, open_store, print_json


def list_(args) -> int:
    store = open_store(args)
    wanted = Filters(args.focus, args.status, args.priority, args.project, args.person, args.due)
    tasks = store.open()
    unreadable = store.unreadable
    if set(args.status) & set(FINAL):
        tasks += store.finished(args.days)
    tasks = [t for t in tasks if matches(t, wanted, store.today)]
    tasks.sort(key=lambda t: (t.when or "9999", t.title.casefold(), t.name))
    if args.count:
        print_json({"count": len(tasks)}) if args.json else print(len(tasks))
    elif args.json:
        found = [t.json() for t in tasks]
        print_json({"today": store.today.isoformat(), "tasks": found, "unreadable": unreadable})
    else:
        print("\n".join(show.line(t) for t in tasks) or "No tasks.")
    if unreadable:
        print(f"bregma: {unreadable} files could not be read and were skipped.", file=sys.stderr)
    return 0


def find(args) -> int:
    store = open_store(args)
    found = more.find(store, args.words, args.archive)
    if args.json:
        rows = [
            f.task.json()
            | {"archived": f.task.archived, "lines": [{"line": i, "text": t} for i, t in f.lines]}
            for f in found
        ]
        print_json({"tasks": rows, "unreadable": store.unreadable})
    else:
        print("\n".join(show.found(f) for f in found) or "Nothing found.")
        if store.unreadable:
            print(f"bregma: {store.unreadable} files could not be read.", file=sys.stderr)
    return 0


def show_(args) -> int:
    store = open_store(args)

    def one(given: str) -> dict:
        task = store.get(more.resolve(store, given)[0])
        return {"task": task}

    return each(args, args.names, one, lambda out: show.full(out["task"]))


def history(args) -> int:
    from .past import history

    store = open_store(args)
    steps = history(store, more.resolve(store, args.name)[0], args.n)
    if args.json:
        print_json({"steps": [s.__dict__ for s in steps]})
    else:
        print("\n".join(show.step(s) for s in steps) or "Nothing is known about it.")
    return 0


def link(args) -> int:
    from ..server import launch

    store = open_store(args)
    task = store.get(more.resolve(store, args.name)[0])
    live = launch.running(disk.state_dir(store.root))
    if not live:
        raise Stop(f"Bregma is not running for {store.root}. Start it with: bregma open", FAILED)
    link = launch.task_page(live, task.name)
    print_json({"link": link}) if args.json else print(link)
    return 0

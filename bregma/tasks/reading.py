"""`bregma task list`, `find`, `show`, `history` and `link`."""

import sys
from collections import Counter

from .. import store as disk
from . import more, show, views
from .filters import Filters, matches
from .model import FINAL
from .terminal import FAILED, Stop, each, open_store, print_json


def list_(args) -> int:
    store = open_store(args)
    wanted = Filters(args.focus, args.status, args.priority, args.project, args.person, args.due, args.tag)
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


def tags(args) -> int:
    """Every tag on an open task or in a view. One that is only in the archive is not in the way."""
    store = open_store(args)
    counts = Counter(tag for task in store.open() for tag in task.tags)
    saved = views.load(store.root)["views"]
    used = {tag for v in saved for tag in v["filters"]["tag"] if tag}
    rows = [
        {"tag": t, "open": counts[t], "views": [v["name"] for v in saved if t in v["filters"]["tag"]]}
        for t in sorted({*counts, *used})
    ]
    if args.json:
        print_json({"tags": rows})
        return 0
    lines = [f"{r['tag']}  {r['open']} open" + "".join(f"; view {n}" for n in r["views"]) for r in rows]
    print(show.plain("\n".join(lines)) or "No tags.")
    return 0


def views_(args) -> int:
    found = views.load(open_store(args).root)["views"]
    if args.json:
        print_json({"views": found})
        return 0
    for view in found:
        used = [f"{k} {', '.join(v) if isinstance(v, list) else v}" for k, v in view["filters"].items() if v]
        print(show.plain(f"{view['name']}  ({'; '.join(used) or 'no filter'})"))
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

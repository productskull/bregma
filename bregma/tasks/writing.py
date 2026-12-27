"""The commands that change tasks. Each prints an id with which `undo` takes it back."""

import re

from . import kept, more, show
from . import tags as words
from .alike import alike
from .errors import Invalid
from .model import FIELDS, clean
from .store import TaskStore
from .terminal import Stop, each, open_store, print_json, texts

VALUE = re.compile(rf"({'|'.join(FIELDS)})=(.*)", re.DOTALL)


def _change(args, store: TaskStore, names: list[str], given_values, add: str = "") -> int:
    """The same fields for one or more tasks, or what `given_values(task)` says for each."""
    fixed = None if callable(given_values) else clean(given_values)
    dry = args.dry_run

    def one(given: str) -> dict:
        name, version = more.resolve(store, given)
        was = store.get(name)
        if args.task_command == "reopen" and not was.closed:
            raise Invalid("It is open already.")  # and keeps its status, such as Waiting
        values = clean(given_values(was)) if fixed is None else fixed
        if fixed is None:
            version = was.version  # worked out from this one, so good only for it
        old = {k: getattr(was, k) for k in values}
        changes = [
            {"field": k, "old": old[k], "new": v}
            for k, v in values.items()
            if old[k] != v or getattr(was, f"{k}_raw", None) is not None
        ]
        if dry or not (changes or add):
            return {"task": was, "changes": changes, "undo": None, "dry_run": dry}
        task = store.change(name, version, values, add=add)
        return {"task": task, "changes": changes, "undo": kept.keep(store.root, [store.last])}

    return each(args, names, one, lambda out: show.change(out, add))


def set_(args) -> int:
    names, values = [], {}
    for word in args.words:
        if match := VALUE.fullmatch(word):
            values[match[1]] = match[2]
        elif "=" in word and re.match(r"\w+=", word):
            raise Stop(f"{word.split('=')[0]} is not a field. Fields: {', '.join(FIELDS)}.")
        else:
            names.append(word)
    if not names or not values:
        raise Stop("Give at least one task and one FIELD=VALUE.")
    if "title" in values and len(names) > 1:
        raise Stop("Several tasks cannot get the same title.")
    return _change(args, open_store(args), names, values)


def status(args) -> int:
    wanted = {"done": "done", "drop": "dropped", "reopen": "open"}[args.task_command]
    store = open_store(args)
    why = getattr(args, "why", "").strip()
    add = f"{more.day(store)}: dropped. {why}" if why else ""
    return _change(args, store, args.names, {"status": wanted}, add)


def tag(args) -> int:
    """`tag` and `untag`."""
    wanted = words.checked(args.tag.split(","))
    if args.task_command == "tag":
        return _change(args, open_store(args), args.names, lambda t: {"tags": [*t.tags, *wanted]})
    return _change(
        args, open_store(args), args.names, lambda t: {"tags": [x for x in t.tags if x not in wanted]}
    )


def _file_name(given: str | None) -> str | None:
    return given if given is None or given.endswith(".md") else f"{given}.md"


def add(args) -> int:
    store = open_store(args)
    fields = {
        k: getattr(args, k)
        for k in ("title", "priority", "status", "scheduled", "due", "project", "assignee")
    }
    fields["waiting_on"], fields["tags"] = args.waiting_on, ",".join(args.tag)
    fields = {k: v for k, v in fields.items() if v}
    note = texts(args.note)[0]
    clean(fields)
    similar = [t for t in store.open() if alike(t.title, args.title)]
    task = None if args.dry_run else store.create(fields, note, _file_name(args.name))
    undo = kept.keep(store.root, [store.last]) if task else None
    if args.json:
        print_json(
            {
                "task": task.json(full=True) if task else None,
                "undo": undo,
                "similar": [t.json() for t in similar],
                "dry_run": args.dry_run,
            }
        )
        return 0
    print(show.change({"task": task, "undo": undo}, "", "added") if task else f"would add: {args.title}")
    if similar:
        print("Open tasks with a similar title:")
        print("\n".join(f"  {show.line(t)}" for t in similar))
    return 0


def _one(args, store: TaskStore, work, words: str) -> int:
    def one(given: str) -> dict:
        name, version = more.resolve(store, given)
        before = store.get(name).version
        task = work(name, version)
        undo = kept.keep(store.root, [store.last]) if task.version != before else None
        return {"task": task, "undo": undo}

    return each(args, [args.name], one, lambda out: show.change(out, "", words))


def edit(args) -> int:
    store = open_store(args)
    old, new = texts(args.old, args.new)
    return _one(args, store, lambda name, version: more.edit(store, name, old, new, version), "note changed")


def note(args) -> int:
    store = open_store(args)
    text = texts(args.text)[0].strip("\n")
    if not text.strip():
        raise Invalid("The text is empty.")
    gap = "\n" if "\n" in text else " "
    text = f"{more.day(store)}:{gap}{text}"
    return _one(args, store, lambda name, version: store.change(name, version, add=text), "note added")


def check(args) -> int:
    store = open_store(args)
    return _one(
        args,
        store,
        lambda name, version: more.tick(store, name, args.text, not args.off, version),
        "unticked" if args.off else "ticked",
    )


def merge(args) -> int:
    store = open_store(args)
    (name, version), (into, into_version) = more.resolve(store, args.name), more.resolve(store, args.into)
    gone, task, changes = more.merge(store, name, into, version, into_version)
    undo = kept.keep(store.root, changes)
    if args.json:
        print_json({"task": task.json(full=True), "merged": gone.json(), "undo": undo})
    else:
        print(show.change({"task": task, "undo": undo}, "", f"took in {gone.name}"))
    return 0


def undo(args) -> int:
    store = open_store(args)
    tasks = kept.undo(store, args.id)
    if args.json:
        print_json({"tasks": [t.json() if t else None for t in tasks]})
    else:
        print("\n".join(f"back: {show.line(t)}" if t else "The added task was removed." for t in tasks))
    return 0

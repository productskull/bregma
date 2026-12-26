"""What the commands need beyond `TaskStore`: search, exact edits of a note, and merging two tasks."""

from dataclasses import dataclass

from ..store import lock
from . import files
from .errors import Changed, Invalid
from .model import CHECKBOX, Task, apply, display
from .store import TaskStore, _note
from .undo import Change


@dataclass
class Found:
    task: Task
    lines: list[tuple[int, str]]  # (number of the line in the note from 1, text)


def day(store: TaskStore) -> str:
    return store.today.strftime("%d.%m.%Y")


def find(store: TaskStore, words: list[str], archive: bool = False) -> list[Found]:
    """Tasks that hold every word, anywhere: title, fields, file name or note. Open ones first."""
    wanted = [w.casefold() for w in words if w.strip()]
    if not wanted:
        raise Invalid("Give at least one word to look for.")
    out = []
    store.unreadable = 0
    for folder, archived in ((store.folder, False), (store.archive if archive else None, True)):
        for name in files.listing(folder):
            try:
                data, info, linked = files.read(folder / name, store.root)
                result = files.analyse(data, store.names, max(info.st_size, len(data)), linked)
                name.encode("utf-8")
            except (OSError, UnicodeEncodeError):
                store.unreadable += 1
                continue
            if not result:
                continue
            parsed, doc = result
            note = display(doc.note()).split("\n")
            head = "\n".join([name, *parsed.values.values(), *(o["value"] for o in parsed.other)])
            whole = f"{head}\n".casefold() + "\n".join(note).casefold()
            if not all(w in whole for w in wanted):
                continue
            hits = [(i, line) for i, line in enumerate(note, 1) if any(w in line.casefold() for w in wanted)]
            out.append(Found(store._task(name, parsed, {}, archived), hits))
    return sorted(out, key=lambda f: (f.task.closed, f.task.when or "9999", f.task.name))


def _edited(store: TaskStore, name: str, version: str | None, change) -> Task:
    """`change(doc)` on the file as it is, under the lock."""
    with lock(store.root):
        path, before, _, doc, archived = store._editable(name, version)
        change(doc)
        after = doc.bytes()
        if len(after) > files.MAX_FILE:
            raise Invalid("The task is too large.")
        store._write(path, before, path, after)
        return store._at(path, after, archived)


def edit(store: TaskStore, name: str, old: str, new: str, version: str | None = None) -> Task:
    """Replace one exact passage of the note."""
    old, new = (_note(t).replace("\r\n", "\n") for t in (old, new))
    if not old:
        raise Invalid("Give the text to replace.")

    def change(doc) -> None:
        note = doc.note()
        count = sum(note.startswith(old, i) for i in range(len(note)))
        if count != 1:
            where = "is not in the note" if not count else f"is in the note {count} times. Give more of it"
            raise Invalid(f"That text {where}. Nothing was written.")
        doc.set_note(note.replace(old, new))

    return _edited(store, name, version, change)


def tick(store: TaskStore, name: str, text: str, checked: bool = True, version: str | None = None) -> Task:
    """Tick the one checkbox whose text is, or holds, `text`."""
    wanted = text.strip().casefold()
    if not wanted:
        raise Invalid("Give the text of the checkbox.")

    def change(doc) -> None:
        boxes = []
        for i in range(doc.start, len(doc.lines)):
            body = doc.lines[i].rstrip("\r\n")
            if match := CHECKBOX.fullmatch(body):
                boxes.append((i, body, match, display(match[3][1:]).strip().casefold()))
        hits = [b for b in boxes if b[3] == wanted] or [b for b in boxes if wanted in b[3]]
        if len(hits) != 1:
            words = "No checkbox has" if not hits else f"{len(hits)} checkboxes have"
            raise Invalid(f"{words} that text. Nothing was written.")
        i, body, match, _ = hits[0]
        if (match[2] != " ") != checked:
            doc.lines[i] = match[1] + ("x" if checked else " ") + match[3] + doc.lines[i][len(body) :]

    return _edited(store, name, version, change)


def merge(
    store: TaskStore, name: str, into: str, version: str | None = None, into_version: str | None = None
) -> tuple[Task, Task, list[Change]]:
    """Add the note of `name` to `into`, and put `name` into the archive as dropped, with a line that
    says where it went. (the archived task, the other one, both changes)."""
    with lock(store.root):
        path, before, info, doc, archived = store._editable(name, version)
        target, target_before, _, target_doc, target_archived = store._editable(into, into_version)
        if path == target:
            raise Invalid("A task cannot be merged into itself.")
        if archived or target_archived:
            raise Invalid("Only open tasks can be merged. Reopen the finished one first.")
        title = info.values["title"] or path.stem
        body = doc.note().strip("\n")
        target_doc.append(f"{day(store)}: merged from {title} ({path.name})", gap=True)
        if body.strip():
            target_doc.append(body, gap=True)
        target_after = target_doc.bytes()
        if len(target_after) > files.MAX_FILE:
            raise Invalid("The task is too large.")
        apply(doc, store.names, {"status": "dropped", "completed": store.today.isoformat()})
        doc.append(f"{day(store)}: merged into {target.name}", gap=True)
        after = doc.bytes()
        place = store._archive_folder() / files.free_name(path.name, store._taken(path))
        store._write(target, target_before, target, target_after)
        changes = [store.last]
        try:
            store._write(path, before, place, after)
        except BaseException:
            if files.current(target) == target_after:
                files.replace(target, target_before)
            raise
        changes.append(store.last)
        return store._at(place, after, True), store._at(target, target_after, False), changes


def resolve(store: TaskStore, given: str) -> tuple[str, str | None]:
    """`NAME`, `NAME.md` or `NAME@VERSION` as (file name, whole version or None).
    A version may be cut short to its first 8 characters or more."""
    name, at, version = given.rpartition("@")
    if not at or not 8 <= len(version) <= 64 or version.strip("0123456789abcdef"):
        name, version = given, ""
    name = name if name.endswith(".md") else f"{name}.md"
    if not version:
        return name, None
    now = store.get(name)
    if not now.version.startswith(version):
        raise Changed(task=now)
    return name, now.version

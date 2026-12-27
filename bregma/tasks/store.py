"""`TaskStore`: list, read, add and change the task files of one workspace."""

import datetime as dt
from pathlib import Path

from ..store import FOLDER, lock
from . import files, order
from .errors import Changed, Gone, Invalid, Missing, NotEditable
from .frontmatter import Doc
from .model import (
    CHECKBOX,
    FINAL,
    LISTS,
    NO_TAGS,
    STATUSES,
    Task,
    apply,
    clean,
    display,
    lift,
    meaning,
    written,
)
from .undo import Change

MAX_NOTE = 1024 * 1024


def _note(text) -> str:
    if not isinstance(text, str) or len(text) > MAX_NOTE:
        raise Invalid("The note must be text of at most 1 MB.")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as err:
        raise Invalid("The note holds characters that cannot be written.") from err
    if "\0" in text:
        raise Invalid("The note holds characters that cannot be written.")
    return text


class TaskStore:
    """`settings` is `workspace.load(root)`. `last` is what the latest write did, for undo."""

    def __init__(self, root: Path, settings, today: dt.date | None = None):
        self.root = Path(root).resolve()
        self.settings = settings
        self.names = settings.fields
        self.today = today or dt.date.today()
        self.last = Change()
        self.unreadable = 0

    # Folders ----------------------------------------------------------------------------------

    @property
    def folder(self) -> Path | None:
        """The tasks folder, when there is one."""
        entry = self.settings.folders["tasks"]
        return entry.real if entry.exists else None

    def wanted_archive(self) -> Path | None:
        """Where the archive is, whether it exists or not; None when it may not be used."""
        base = self.folder or self.root / self.settings.folders["tasks"].path
        try:
            tasks = base.resolve()
            real = (tasks / self.settings.archive).resolve()
        except (OSError, RuntimeError, ValueError):
            return None
        usable = (
            real.is_relative_to(self.root) and not real.is_relative_to(self.root / FOLDER) and real != tasks
        )
        return real if usable else None

    @property
    def archive(self) -> Path | None:
        real = self.wanted_archive()
        return real if real and real.is_dir() else None

    def _tasks_folder(self) -> Path:
        entry = self.settings.folders["tasks"]
        if self.folder:
            return self.folder
        path = Path(entry.path)
        if path.is_absolute():
            raise Invalid("The tasks folder must stay inside the workspace.")
        real = files.make_folder(self.root / path, self.root)
        entry.exists, entry.real = True, real
        return real

    def _archive_folder(self) -> Path:
        wanted = self.wanted_archive()
        if wanted is None:
            raise Invalid("The archive folder (tasks.archive) must be a folder inside the workspace.")
        return files.make_folder(wanted, self.root)

    def _taken(self, *except_paths: Path) -> set[str]:
        out = set()
        for folder in (self.folder, self.archive):
            out |= {files.same(n) for n in files.listing(folder) if folder / n not in except_paths}
        return out

    # Reading ----------------------------------------------------------------------------------

    def _task(self, name: str, info: files.Parsed, places: dict, archived: bool) -> Task:
        values = meaning(info.values)
        task = Task(
            name=name,
            version=info.version,
            editable=info.editable,
            title=info.values["title"] or display(name.removesuffix(".md")),
            checks=dict(info.checks),
            place=places.get(files.same(name)),
            archived=archived,
            **values,
        )
        lift(task, self.today)
        return task

    def _places(self) -> dict:
        return {files.same(n): i for i, n in enumerate(order.read(self.root))}

    def _scan(self, folder: Path | None, places: dict, archived: bool) -> list[Task]:
        try:
            names = files.listing(folder)
        except OSError:
            self.unreadable += 1
            return []
        out = []
        for name in names:
            try:
                name.encode("utf-8")
                info = files.parsed(folder / name, self.root, self.names)
            except (OSError, UnicodeEncodeError):
                self.unreadable += 1
                continue
            if info:
                out.append(self._task(name, info, places, archived))
        return out

    def open(self) -> list[Task]:
        """Every task that is not closed: by place, then date, then title."""
        self.unreadable = 0
        found = [t for t in self._scan(self.folder, self._places(), False) if not t.closed]
        found.sort(
            key=lambda t: (t.place is None, t.place or 0, t.when or "9999", t.title.casefold(), t.name)
        )
        return found

    def finished(self, days: int) -> list[Task]:
        """Done and dropped tasks whose `completed` is within the last `days` days, newest first."""
        places = self._places()
        unreadable = self.unreadable
        here = self._scan(self.folder, places, False)
        seen = {files.same(t.name) for t in here}
        there = [t for t in self._scan(self.archive, places, True) if files.same(t.name) not in seen]
        self.unreadable = unreadable
        since = (self.today - dt.timedelta(days=days - 1)).isoformat()
        found = [t for t in here + there if t.closed and t.completed and t.completed >= since]
        found.sort(key=lambda t: t.name)
        found.sort(key=lambda t: t.completed, reverse=True)
        return found

    def _locate(self, name: str) -> tuple[Path, bytes, files.Parsed, Doc, bool]:
        """The task called `name`: in the tasks folder, else in the archive. Read fresh."""
        files.check_name(name)
        for folder, archived in ((self.folder, False), (self.archive, True)):
            try:
                entry = files.find(folder, name)
                if entry is None:
                    continue
                data, info, linked = files.read(folder / entry, self.root)
            except OSError:
                continue
            result = files.analyse(data, self.names, max(info.st_size, len(data)), linked)
            if result:
                return folder / entry, data, result[0], result[1], archived
        raise Missing()

    def _full(self, path: Path, info: files.Parsed, doc: Doc, archived: bool) -> Task:
        task = self._task(path.name, info, self._places(), archived)
        task.note, task.other = display(doc.note()), info.other
        return task

    def _at(self, path: Path, data: bytes, archived: bool) -> Task:
        info, doc = files.analyse(data, self.names, len(data), False)
        return self._full(path, info, doc, archived)

    def get(self, name: str) -> Task:
        path, _, info, doc, archived = self._locate(name)
        return self._full(path, info, doc, archived)

    # Writing ----------------------------------------------------------------------------------

    def _editable(self, name: str, version: str | None):
        """Under the lock: the file as it is, if it is the one the change was made on."""
        path, data, info, doc, archived = self._locate(name)
        if version is not None and info.version != version:
            raise Changed(task=self._full(path, info, doc, archived))
        if not info.editable:
            raise NotEditable()
        return path, data, info, doc, archived

    def create(self, fields: dict, note: str = "", name: str | None = None) -> Task:
        """A new open task. A given `name` that exists, also in the archive, raises `Changed`."""
        values = clean(fields)
        if not values.get("title"):
            raise Invalid("A task needs a title.")
        values.setdefault("status", "open")
        if values["status"] in FINAL or values.get("completed"):
            raise Invalid("A new task starts open.")
        if values.get("scheduled") and not self.names["scheduled"]:
            raise Invalid("This workspace keeps one date for each task. See tasks.fields in the settings.")
        if values.get("tags") and not self.names["tags"]:
            raise Invalid(NO_TAGS)
        note = _note(note or "")
        if name is not None:
            try:
                files.check_name(name)
                name.encode("utf-8")
                if len(name.encode()) > 240 or any(ord(c) < 32 for c in name):
                    raise Missing()
            except (Missing, UnicodeEncodeError) as err:
                raise Invalid("That is not a file name for a task.") from err
        keys = ["title", "status", "priority", *(["scheduled"] if self.names["scheduled"] else []), "due"]
        keys += [k for k in ("project", "assignee", "waiting_on", "tags") if values.get(k)]
        lines = ["---"]
        for key in keys:
            text = written(key, values.get(key, [] if key in LISTS else ""))
            lines.append(f"{self.names[key]}: {text}" if text else f"{self.names[key]}:")
        doc = Doc.parse(("\n".join([*lines, "---"]) + "\n").encode())
        doc.set_note(note)
        data = doc.bytes()
        if len(data) > files.MAX_FILE:
            raise Invalid("The task is too large.")
        with lock(self.root):
            folder = self._tasks_folder()
            taken = self._taken()
            if name is None:
                name = files.free_name(files.slug(values["title"]) + ".md", taken)
            elif files.same(name) in taken:
                raise Changed("A task with that file name exists already.", self._existing(name))
            try:
                files.add(folder / name, data)
            except FileExistsError as err:
                raise Changed("A file with that name exists already.", self._existing(name)) from err
            self.last = Change(new=folder / name, after=data)
            return self._at(folder / name, data, False)

    def _existing(self, name: str) -> Task | None:
        try:
            return self.get(name)
        except Missing:
            return None

    def change(
        self,
        name: str,
        version: str | None,
        set: dict | None = None,
        note: str | None = None,
        add: str = "",
    ) -> Task:
        """Change fields, the note or both; `add` goes to the end of the note. `done` and `dropped`
        move the file to the archive, an open status moves it back."""
        values, add = clean(set or {}), _note(add)
        if note is not None:
            note = _note(note)
        with lock(self.root):
            path, before, info, doc, archived = self._editable(name, version)
            target, in_archive = path, archived
            status = values.get("status")
            if status in STATUSES:
                now = self._task(path.name, info, {}, archived)
                changed = status != now.status or now.status_raw is not None
                if "completed" not in values:
                    if status in FINAL and (changed or not now.completed):
                        values["completed"] = self.today.isoformat()
                    elif status not in FINAL and now.closed:
                        values["completed"] = None
                if status in FINAL and not archived:
                    folder = self._archive_folder()
                    target, in_archive = folder / files.free_name(path.name, self._taken(path)), True
                elif status not in FINAL and archived:
                    folder = self._tasks_folder()
                    target, in_archive = folder / files.free_name(path.name, self._taken(path)), False
            apply(doc, self.names, values)
            if note is not None and note != display(doc.note()):
                doc.set_note(note)
            if add.strip():
                doc.append(add, gap=True)
            after = doc.bytes()
            if len(after) > files.MAX_FILE:
                raise Invalid("The task is too large.")
            self._write(path, before, target, after)
            return self._at(target, after, in_archive)

    def _write(self, path: Path, before: bytes, target: Path, after: bytes) -> None:
        """First the new content where the file is, then the move."""
        self.last = Change()
        if after != before:
            files.replace(path, after)
        if target != path:
            try:
                files.move(path, target)
            except BaseException:
                # once the new place holds it, both keep the same content; else take the change back
                if after != before and files.current(target) != after and files.current(path) == after:
                    files.replace(path, before)
                raise
        if after != before or target != path:
            self.last = Change(path, before, target, after)

    def check(self, name: str, version: str, line: int, text: str, checked: bool) -> Task:
        """Tick or untick the checkbox in line `line` (from 0) of the note."""
        if type(line) is not int or not isinstance(text, str) or type(checked) is not bool:
            raise Invalid("A checkbox needs its line number, its text and checked true or false.")
        with lock(self.root):
            path, before, info, doc, archived = self._editable(name, version)
            i = doc.start + line
            if line < 0 or i >= len(doc.lines):
                raise Changed(task=self._at(path, before, archived))
            body = doc.lines[i].rstrip("\r\n")
            if display(body) != text.rstrip("\r\n"):
                raise Changed(task=self._at(path, before, archived))
            match = CHECKBOX.fullmatch(body)
            if not match:
                raise Invalid("That line has no checkbox.")
            if (match[2] != " ") != checked:
                mark = "x" if checked else " "
                doc.lines[i] = match[1] + mark + match[3] + doc.lines[i][len(body) :]
            after = doc.bytes()
            self._write(path, before, path, after)
            return self._at(path, after, archived)

    def append_note(self, name: str, text: str) -> Task:
        """Add lines at the end of the note, on the file as it is now."""
        text = _note(text)
        with lock(self.root):
            path, before, info, doc, archived = self._editable(name, None)
            if text.strip("\r\n"):
                doc.append(text)
            after = doc.bytes()
            if len(after) > files.MAX_FILE:
                raise Invalid("The task is too large.")
            self._write(path, before, path, after)
            return self._at(path, after, archived)

    def undo(self, change: Change) -> Task | None:
        """Put the exact file back, if it is still what the change left. None: it was removed."""
        with lock(self.root):
            if change.new is None:
                return None
            if not self._safe(change.new) or files.current(change.new) != change.after:
                raise Gone("The file has changed since, so it was left as it is.")
            if change.old is None:
                change.new.unlink()
                return None
            if change.old != change.new and (not self._safe(change.old) or change.old.exists()):
                raise Gone("The file has changed since, so it was left as it is.")
            if change.before != change.after:
                files.replace(change.new, change.before)
            if change.old != change.new:
                files.make_folder(change.old.parent, self.root)
                files.move(change.new, change.old)
            return self._at(change.old, change.before, change.old.parent == self.archive)

    def _safe(self, path: Path) -> bool:
        """Still in one of the two folders, which may have been swapped for a link meanwhile."""
        return path.parent in (self.folder, self.archive) and not path.is_symlink()

    # Order ------------------------------------------------------------------------------------

    def place(self, name: str, above: list, before: str | None) -> list[str]:
        """Move `name` in the one order. `above` is what is seen above the drop point."""
        if not isinstance(above, list) or len(above) > order.LIMIT:
            raise Invalid("above must be a list of file names.")
        if not all(isinstance(n, str) for n in above) or not (before is None or isinstance(before, str)):
            raise Invalid("above must be a list of file names, before a name or null.")
        known = {files.same(t.name): t.name for t in self.open()}
        if not isinstance(name, str) or files.same(name) not in known:
            raise Missing()
        name = known[files.same(name)]
        above = [known[files.same(n)] for n in above if files.same(n) in known]
        above = [n for n in dict.fromkeys(above) if n != name]
        before = known.get(files.same(before)) if before else None
        existing = set()
        for folder in (self.folder, self.archive):
            existing |= {files.same(n) for n in files.listing(folder)}
        return order.place(self.root, name, above, before, existing)

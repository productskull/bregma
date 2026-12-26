"""Where everything of one wiki is, and writing files there."""

import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path

from .. import store, workspace
from . import Stop

MODEL = "sonnet"
WHERE = "where-to-look.md"
ME = "me.md"
MAX_ME = 20_000
MAX_TEXT = 4 * 1024 * 1024


def now() -> dt.datetime:
    return dt.datetime.now().astimezone().replace(microsecond=0)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def one_line(value, limit: int = 300) -> str:
    """Outside text as one harmless line."""
    text = "".join(c if c.isprintable() else " " for c in value) if isinstance(value, str) else ""
    return " ".join(text.split())[:limit].strip()


def day(value) -> str:
    """`value` when it is a real day like 2030-03-10, otherwise nothing."""
    try:
        return dt.date.fromisoformat(str(value).strip()[:10]).isoformat()
    except ValueError:
        return ""


def shown(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}" if iso else ""


class Place:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        data, damaged = store.read_settings(self.root)
        self.damaged = damaged
        folders = workspace.load(self.root).folders
        self.wiki_path = folders["wiki"].path
        self.exists = folders["wiki"].exists
        self.wiki = self._folder(folders["wiki"])
        self.inbox = self._folder(folders["inbox"])
        self.sources = self._folder(folders["sources"])
        self.own = self.root / store.FOLDER / "wiki"
        self.feed, self.corrections = self.own / "feed", self.own / "corrections"
        self.where = self.root / WHERE
        self.named = workspace.short_text(data.get("person"), 80)
        self.person = self.named or "The owner"
        self.me = self.root / ME
        self.language = "German" if data.get("language") == "de" else "English"
        given = data.get("wiki")
        self.model = given.get("model", MODEL) if isinstance(given, dict) else MODEL
        self.state = store.state_dir(self.root)
        self.last, self.work = self.state / "wiki-last", self.state / "wiki-work"

    def _folder(self, folder: workspace.Folder) -> Path:
        path = (self.root / folder.path).resolve()
        if path == self.root or not path.is_relative_to(self.root):
            raise Stop(f"The folder {folder.path} must stay inside the workspace.")
        return path

    def about_me(self) -> str:
        """What me.md at the top says, only from a plain file."""
        if self.me.is_symlink() or not self.me.is_file():
            return ""
        with self.me.open("rb") as file:
            return file.read(MAX_ME * 4).decode("utf-8-sig", "replace")[:MAX_ME]

    def ready(self) -> None:
        """Says what is wrong before anything is touched."""
        if self.damaged:
            raise Stop(self.damaged)
        if not self.exists:
            raise Stop("This workspace has no wiki folder. bregma setup makes it.")
        if not isinstance(self.model, str) or not re.fullmatch(r"[A-Za-z0-9][\w.\[\]-]{0,60}", self.model):
            raise Stop("wiki.model in the settings is not the name of a model.")

    def write(self, path: Path, data: bytes) -> None:
        """Into a folder of this wiki, never through a link that leads elsewhere."""
        base = self.state if path.is_relative_to(self.state) else self.root
        if not path.parent.resolve().is_relative_to(base.resolve()):
            raise Stop(f"{path.name} would be written outside the workspace.")
        path.parent.mkdir(parents=True, exist_ok=True)
        with store.open_dir(path.parent.resolve()) as fd:
            store.write_atomic(fd, path.name, data, 0o644)

    def write_json(self, path: Path, data) -> None:
        self.write(path, store.dumps(data))

    # what a run is doing, for the page and for the next run

    @contextlib.contextmanager
    def only_one(self):
        fd = self._lock()
        if fd is None:
            raise Stop("Another run is going on.")
        try:
            yield
        finally:
            os.close(fd)

    def _lock(self) -> int | None:
        fd = os.open(self.state / "wiki.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            os.close(fd)
            return None

    def is_running(self) -> bool:
        fd = self._lock()
        if fd is None:
            return True
        os.close(fd)
        return False

    def progress(self) -> dict:
        try:
            data = json.loads((self.state / "wiki-run.json").read_bytes())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def tell(self, **news) -> None:
        self.write_json(self.state / "wiki-run.json", self.progress() | news)

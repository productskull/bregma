"""What waits in the inbox, and the originals that are kept."""

import json
import re
import shutil
import stat
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from ..tasks.frontmatter import Doc, quote
from . import Failed, Missing
from .pages import SOURCE_ID
from .place import Place, day, now, one_line, sha

TEXT = (".md", ".markdown", ".txt", ".csv", ".tsv", ".vtt", ".srt")
PDF = ".pdf"
UNFINISHED = (".part", ".crdownload", ".download", ".tmp")
MAX_CHARS = 400_000
MAX_BYTES = 100 * 1024 * 1024
MAX_FILES = 200
ABOUT = ("title", "from", "date", "link")
# the last part of a link that says how a document is opened, not which one it is
WAYS = ("edit", "view", "preview", "copy")


@dataclass
class Item:
    """One thing that waits: a file, a folder, or a correction by the person."""

    path: Path
    kind: str = "document"
    files: dict[str, bytes] = field(default_factory=dict)
    id: str = ""

    @property
    def name(self) -> str:
        return "Correction" if self.kind == "correction" else self.path.name

    def read(self) -> "Item":
        files, size = {}, 0
        for path in self._paths():
            size += path.stat().st_size
            if size > MAX_BYTES or len(files) >= MAX_FILES:
                raise Failed("It is too large: at most 200 files and 100 MB together.")
            name = path.relative_to(self.path).as_posix() if self.path.is_dir() else path.name
            files[name] = path.read_bytes()
        if self.path.is_dir():
            whole = "\n".join(f"{sha(data)} {name}" for name, data in sorted(files.items())).encode()
        else:
            whole = next(iter(files.values()), b"")
        self.files, self.id = files, f"s-{sha(whole)[:8]}"
        self.sha = sha(whole)
        return self

    def _paths(self) -> list[Path]:
        mode = self.path.lstat().st_mode
        if stat.S_ISREG(mode):
            return [self.path]
        if not stat.S_ISDIR(mode):
            raise Failed("It is a link, not a file.")
        out = []
        for path in sorted(self.path.rglob("*")):
            if path.is_symlink():
                raise Failed("The folder holds a link. Put the file itself there.")
            if path.is_file() and not any(p.startswith(".") for p in path.relative_to(self.path).parts):
                out.append(path)
        return out

    def readable(self) -> list[str]:
        return [n for n in self.files if Path(n).suffix.lower() in (*TEXT, PDF)]

    def unchanged(self) -> bool:
        try:
            return Item(self.path, self.kind).read().id == self.id
        except (OSError, Failed):
            return False

    def remove(self) -> None:
        """Out of the inbox, once the original is kept."""
        if self.path.is_dir() and not self.path.is_symlink():
            shutil.rmtree(self.path)
        else:
            self.path.unlink(missing_ok=True)


def waiting(place: Place) -> list[Item]:
    """Corrections first, then the inbox by age."""
    out = []
    if place.corrections.is_dir():
        out = [Item(p, "correction") for p in sorted(place.corrections.glob("*.md"))]
    found = []
    if place.inbox.is_dir():
        for path in place.inbox.iterdir():
            if path.name.startswith(".") or path.suffix.lower() in UNFINISHED:
                continue
            found.append((path.lstat().st_mtime, path.name, Item(path)))
    return out + [item for _, _, item in sorted(found, key=lambda f: f[:2])]


def slug(text: str, limit: int = 50) -> str:
    text = text.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text)[:limit].strip("-") or "source"


def about(data: bytes) -> tuple[dict, str]:
    """The block at the top, and the text below it."""
    text = data.decode("utf-8-sig", "replace")
    doc = Doc.parse(data)
    if doc is None or not doc.closed:
        return {}, text
    keys = doc.keys()
    known = {key: one_line(doc.value(keys[key])[0]) for key in ABOUT if key in keys}
    return known, "".join(doc.lines[doc.end + 1 :]).encode("utf-8", "surrogateescape").decode(
        "utf-8", "replace"
    )


def document(text: str, **known: str) -> bytes:
    """A Markdown file with a block at the top."""
    rows = [f"{key}: {quote(one_line(known.get(key, '')))}" for key in ABOUT if one_line(known.get(key, ""))]
    head = "\n".join(["---", *rows, "---", "", ""]) if rows else ""
    return (head + text.strip() + "\n").encode("utf-8", "replace")


def put(folder: Path, place: Place, name: str, data: bytes) -> Path:
    """A new file under a free name."""
    stem, suffix = Path(name).stem, Path(name).suffix
    for n in range(1, 1000):
        path = folder / (f"{stem}{suffix}" if n == 1 else f"{stem}-{n}{suffix}")
        if not path.exists() and not path.is_symlink():
            place.write(path, data)
            return path
    raise Failed("There are too many files with this name in the inbox.")


def add(place: Place, text: str, **known: str) -> Path:
    first = next((one_line(line.lstrip("# ")) for line in text.splitlines() if line.strip()), "")
    title = one_line(known.get("title", "")) or first[:60]
    return put(
        place.inbox, place, f"{slug(title)}.md", document(text, **known | {"date": day(known.get("date"))})
    )


def correct(place: Place, text: str, page: str, line: str) -> Path:
    said = f"About the page {page}" if page else "About the wiki"
    if line:
        said += f', the line "{one_line(line, 500)}"'
    stamp = now()
    body = document(
        f"{said}:\n\n{text.strip()}",
        title="Correction",
        date=stamp.date().isoformat(),
        **{"from": place.person},
    )
    return put(place.corrections, place, f"{stamp:%Y%m%dT%H%M%S}.md", body)


# The originals --------------------------------------------------------------------------------


def known(place: Place) -> dict[str, dict]:
    """Every kept source by its id, with `folder` and `main`, the file a page links to."""
    out = {}
    for path in place.sources.glob("*/*/*/source.json"):
        try:
            one = json.loads(path.read_bytes())
            if not SOURCE_ID.fullmatch(one["id"]):
                continue
            out[one["id"]] = with_place(one, path.parent.relative_to(place.root).as_posix())
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def with_place(one: dict, folder: str) -> dict:
    out = {key: one_line(one.get(key)) for key in (*ABOUT, "kind", "received", "name", "sha256")}
    out |= {"id": one["id"], "folder": folder, "date": day(out["date"])}
    out["main"] = f"{folder}/{one_line(one.get('main')) or 'original.md'}"
    return out


def link_key(link: str) -> str:
    """A web link in one form, to tell whether two name the same document. Otherwise nothing."""
    form = r"(https?)://([^/?#\s\[\]]+)([^?#\s]*)(?:\?([^#\s]*))?(?:#\S*)?"
    found = re.fullmatch(form, link.strip(), re.IGNORECASE)
    if not found:
        return ""
    path = found[3].rstrip("/")
    head, _, last = path.rpartition("/")
    where = f"{found[1]}://{found[2]}".lower()
    if last in WAYS:
        return where + head.rstrip("/")
    # here the query may say which document it is: open?id=1 and open?id=2
    query = sorted(p for p in (found[4] or "").split("&") if p and not p.startswith(("utm_", "usp=")))
    return where + path + ("?" + "&".join(query) if query else "")


def versions(kept: dict[str, dict], source: dict) -> list[str]:
    """The ids of the earlier versions of a document, newest last. Nothing when this is no next one."""
    key = link_key(source["link"])
    if source["kind"] != "document" or not key:
        return []
    found = [
        one for one in kept.values()
        if one["id"] != source["id"] and one["kind"] == "document" and link_key(one["link"]) == key
    ]  # fmt: skip
    found.sort(key=lambda one: (one["date"] or one["received"][:10], one["received"]))
    if found and source["date"] and found[-1]["date"] and source["date"] < found[-1]["date"]:
        return []
    return [one["id"] for one in found]


def text_of(place: Place, one: dict) -> str:
    """The text of a kept source, without its block."""
    folder = place.root / one["folder"]
    for path in (folder / "text.md", place.root / one["main"]):
        if path.is_file() and path.resolve().is_relative_to(place.sources):
            return about(path.read_bytes())[1]
    raise Missing("The text of this source is gone.")


def folder_for(place: Place, received: str, title: str, source_id: str) -> str:
    """Where a source goes: a free folder, or the one it already has from a run that was killed."""
    base = place.sources / received[:4] / received[5:7]
    for n in range(1, 1000):
        folder = base / (f"{received[:10]}-{slug(title)}" + ("" if n == 1 else f"-{n}"))
        try:
            mine = json.loads((folder / "source.json").read_bytes()).get("id") == source_id
        except (OSError, ValueError, AttributeError):
            mine = False
        if mine or not folder.exists():
            return folder.relative_to(place.root).as_posix()
    raise Failed("There are too many sources with this title on one day.")

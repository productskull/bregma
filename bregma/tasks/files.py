"""The task folder and its archive on disk: listing, safe reading, adding and moving, names."""

import errno
import hashlib
import os
import secrets
import stat
import unicodedata
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from ..store import open_dir, write_atomic
from .errors import Invalid, Missing
from .frontmatter import Doc
from .model import FIELDS, checkboxes, display, field_value

MAX_FILE = 2 * 1024 * 1024  # a larger file is read but not changed
HEAD = 64 * 1024
STEM = 60
LETTERS = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "æ": "ae", "ø": "o", "œ": "oe", "ł": "l", "đ": "d"}
_cache: dict[tuple, tuple] = {}


@dataclass(frozen=True)
class Parsed:
    """What a list needs from a file, without keeping its note."""

    version: str
    editable: bool
    values: dict
    other: list
    checks: dict


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def listing(folder: Path | None) -> list[str]:
    """The `*.md` entries directly in a folder. Raises OSError; a missing folder is empty."""
    if folder is None:
        return []
    try:
        with os.scandir(folder) as entries:
            return sorted(
                e.name
                for e in entries
                if e.name.endswith(".md") and not e.name.startswith(".") and not e.is_dir()
            )
    except FileNotFoundError:
        return []


def read(path: Path, root: Path, limit: int = MAX_FILE + 1) -> tuple[bytes, os.stat_result, bool]:
    """(bytes, stat, is a link) of a regular file that stays inside the workspace. OSError if not."""
    linked = path.is_symlink()
    try:
        real = path.resolve(strict=True)
    except RuntimeError as err:
        raise OSError(errno.ELOOP, "a loop of links") from err
    if not real.is_relative_to(root):
        raise OSError(errno.EACCES, "leads outside the workspace")
    fd = os.open(real, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise OSError(errno.EINVAL, "not a file")
        return f.read(limit), info, linked


def analyse(data: bytes, names: dict[str, str], size: int, linked: bool) -> tuple[Parsed, Doc] | None:
    """None when the file is not a task."""
    big = size > MAX_FILE
    doc = Doc.parse(data[:HEAD] if big else data)
    if doc is None:
        return None
    keys = doc.keys()
    values = {name: field_value(doc, keys, names, name) for name in FIELDS}
    used = set(names.values())
    other = [
        {"key": display(k), "value": "" if doc.nested(i) else display(doc.value(i)[0])}
        for k, i in keys.items()
        if k not in used
    ]
    version = digest(data + str(size).encode()) if big else digest(data)
    editable = doc.closed and not big and not linked
    return Parsed(version, editable, values, other, checkboxes(doc.lines[doc.start :])), doc


def parsed(path: Path, root: Path, names: dict[str, str]) -> Parsed | None:
    """Like `analyse`, remembered until the file's size or times change. OSError if unreadable."""
    info = os.stat(path)
    key = (str(path), tuple(names.values()), str(root))
    mark = (info.st_mtime_ns, info.st_ctime_ns, info.st_size, info.st_ino, path.is_symlink())
    hit = _cache.get(key)
    if hit and hit[0] == mark:
        return hit[1]
    if not stat.S_ISREG(info.st_mode):
        raise OSError(errno.EINVAL, "not a file")
    data, info, linked = read(path, root)
    result = analyse(data, names, max(info.st_size, len(data)), linked)
    value = result[0] if result else None
    if len(_cache) > 20_000:
        _cache.clear()
    _cache[key] = (mark, value)
    return value


# Names ----------------------------------------------------------------------------------------


def same(name: str) -> str:
    """Names that a disk may treat as one: composed or not (macOS), upper or lower case."""
    return unicodedata.normalize("NFC", name).casefold()


def check_name(name: str) -> str:
    if (
        not isinstance(name, str)
        or not name.endswith(".md")
        or name.startswith(".")
        or ".." in name
        or any(c in name for c in "/\\\0")
    ):
        raise Missing()
    return name


def find(folder: Path | None, name: str) -> str | None:
    """The entry of the folder's own listing that is `name`, composed or not."""
    entries = listing(folder)
    if name in entries:
        return name
    wanted = unicodedata.normalize("NFC", name)
    return next((e for e in entries if unicodedata.normalize("NFC", e) == wanted), None)


def slug(title: str) -> str:
    text = unicodedata.normalize("NFC", title).lower()
    text = "".join(LETTERS.get(c, c) for c in text)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    words = "".join(c if c.isascii() and c.isalnum() else " " for c in text).split()
    return "-".join(words)[:STEM].rstrip("-") or "task"


def free_name(name: str, taken: set[str]) -> str:
    """`name`, or with `-2`, `-3` ... before the ending until no one has it."""
    stem = name.removesuffix(".md")
    candidate, number = name, 1
    while same(candidate) in taken:
        number += 1
        tail = f"-{number}"
        short = stem[: STEM - len(tail)].rstrip("-") if len(stem) <= STEM else stem
        candidate = f"{short}{tail}.md"
    return candidate


# Writing --------------------------------------------------------------------------------------


def current(path: Path) -> bytes | None:
    """The bytes of a plain file that is not a link, or None."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as f:
        return f.read(MAX_FILE + 1) if stat.S_ISREG(os.fstat(f.fileno()).st_mode) else None


def replace(path: Path, data: bytes) -> None:
    """Swap new content into an existing file, keeping its mode."""
    with open_dir(path.parent) as fd:
        mode = stat.S_IMODE(os.stat(path.name, dir_fd=fd, follow_symlinks=False).st_mode)
        write_atomic(fd, path.name, data, mode)


def add(path: Path, data: bytes, mode: int = 0o644) -> None:
    """A new file, whole or not at all. FileExistsError rather than write over one."""
    with open_dir(path.parent) as fd:
        tmp = f".{secrets.token_hex(8)}.tmp"
        out = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=fd)
        try:
            with os.fdopen(out, "wb") as f:
                os.fchmod(f.fileno(), mode)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(tmp, path.name, src_dir_fd=fd, dst_dir_fd=fd)
            except FileExistsError:
                raise
            except OSError:  # a disk without hard links
                if os.path.lexists(path):
                    raise FileExistsError(errno.EEXIST, "exists") from None
                os.rename(tmp, path.name, src_dir_fd=fd, dst_dir_fd=fd)
        finally:
            with suppress(FileNotFoundError):
                os.unlink(tmp, dir_fd=fd)
        os.fsync(fd)


def move(source: Path, target: Path) -> None:
    """The file gets its new place before it leaves the old one, and never writes over a file.
    A crash between the two leaves it in both places with the same content."""
    with open_dir(source.parent) as src, open_dir(target.parent) as dst:
        try:
            os.link(source.name, target.name, src_dir_fd=src, dst_dir_fd=dst, follow_symlinks=False)
        except FileExistsError:
            raise
        except OSError:  # another disk, or one without hard links
            data = current(source)
            if data is None:
                raise
            add(target, data, stat.S_IMODE(os.stat(source.name, dir_fd=src).st_mode))
        os.fsync(dst)
        os.unlink(source.name, dir_fd=src)
        os.fsync(src)


def make_folder(path: Path, root: Path) -> Path:
    """Create the tasks or archive folder, checked to stay in the workspace after links."""
    try:
        if not path.resolve().is_relative_to(root):
            raise Invalid("The folder must stay inside the workspace.")
        path.mkdir(parents=True, exist_ok=True)
        real = path.resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as err:
        raise Invalid("The folder for tasks cannot be made.") from err
    if not real.is_relative_to(root):
        raise Invalid("The folder must stay inside the workspace.")
    return real

"""Safe reading and writing of the files Bregma keeps.

In the workspace those are the JSON files in `.bregma/`. On this computer it is the state folder
(`~/.bregma`, or `BREGMA_STATE_DIR`): secrets, the running server, the last folder. Opening and
reading never writes into the workspace. A damaged file is never overwritten.
"""

import errno
import fcntl
import hashlib
import json
import math
import os
import secrets
import stat
from collections.abc import Callable
from contextlib import contextmanager, suppress
from pathlib import Path

FOLDER = ".bregma"
SETTINGS = "workspace.json"
NAMED = f"{FOLDER}/{SETTINGS}"
MAX_JSON = 1024 * 1024


class Damaged(Exception):
    """A file or folder that must be left as it is. The words are for the person."""


def loads(raw: bytes):
    """JSON that refuses NaN, numbers beyond range, repeated keys and absurd nesting."""

    def pairs(items):
        out = dict(items)
        if len(out) != len(items):
            raise ValueError("a key is repeated")
        return out

    def number(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("a number is out of range")
        return value

    def constant(text):
        raise ValueError(f"{text} is not JSON")

    try:
        return json.loads(
            raw.decode("utf-8-sig"), object_pairs_hook=pairs, parse_float=number, parse_constant=constant
        )
    except RecursionError as err:
        raise ValueError("nested too deeply") from err


def dumps(data) -> bytes:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:  # half a surrogate pair in a key the app does not know
        return (json.dumps(data, indent=2) + "\n").encode("ascii")


def write_atomic(dir_fd: int, name: str, data: bytes, mode: int = 0o600) -> None:
    """A temporary file in the same folder, flushed, then swapped in."""
    tmp = f".{name[:40]}.{secrets.token_hex(6)}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=dir_fd)
    try:
        with os.fdopen(fd, "wb") as f:
            os.fchmod(f.fileno(), mode)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException:
        with suppress(FileNotFoundError):
            os.unlink(tmp, dir_fd=dir_fd)
        raise
    os.fsync(dir_fd)


@contextmanager
def open_dir(path: Path):
    """A folder that is not a symbolic link, held open so it cannot be swapped under us."""
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield fd
    finally:
        os.close(fd)


# This computer --------------------------------------------------------------------------------


def state_home() -> Path:
    path = Path(os.environ.get("BREGMA_STATE_DIR") or Path.home() / ".bregma")
    if not path.is_dir():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.chmod(0o700)
    return path


def state_dir(root: Path) -> Path:
    """The private folder for one workspace on this computer."""
    digest = hashlib.sha256(os.fsencode(Path(root).resolve())).hexdigest()[:16]
    path = state_home() / digest
    path.mkdir(mode=0o700, exist_ok=True)
    if path.is_symlink():
        raise Damaged(f"{path} is a symbolic link and is not used.")
    path.chmod(0o700)
    return path


def remember(root: Path) -> None:
    with open_dir(state_home().resolve()) as fd:
        write_atomic(fd, "last.json", dumps({"path": str(root)}))


def last_workspace() -> Path | None:
    try:
        path = loads((state_home() / "last.json").read_bytes())["path"]
        return Path(path) if isinstance(path, str) and path else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


@contextmanager
def lock(root: Path, name: str = "lock"):
    fd = os.open(state_dir(root) / name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


# The workspace --------------------------------------------------------------------------------


def _check_folder(folder: Path) -> bool:
    """True when `.bregma` is a real folder, False when there is none."""
    try:
        mode = os.lstat(folder).st_mode
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(mode):
        raise Damaged(f"{FOLDER} is a symbolic link and is not used.")
    if not stat.S_ISDIR(mode):
        raise Damaged(f"{FOLDER} is not a folder.")
    return True


def _raw(root: Path, name: str) -> bytes | None:
    """The bytes of a file in `.bregma`, None when there is none. At most MAX_JSON + 1."""
    named = f"{FOLDER}/{name}"
    folder = Path(root) / FOLDER
    try:
        if not _check_folder(folder):
            return None
        with open_dir(folder) as dir_fd:
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            fd = os.open(name, flags, dir_fd=dir_fd)
            with os.fdopen(fd, "rb") as f:
                if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                    raise Damaged(f"{named} is not a file.")
                return f.read(MAX_JSON + 1)
    except FileNotFoundError:
        return None
    except OSError as err:
        if err.errno == errno.ELOOP:
            raise Damaged(f"{named} is a symbolic link and is not used.") from err
        raise Damaged(f"{named} cannot be read.") from err


def load_file(root: Path, name: str) -> tuple[object, bytes | None]:
    """(JSON, bytes) of a file in `.bregma`, (None, None) without one. Raises Damaged."""
    raw = _raw(root, name)
    if raw is None:
        return None, None
    try:
        data = loads(raw) if len(raw) <= MAX_JSON else None
    except ValueError:
        data = None
    if data is None:
        raise Damaged(f"{FOLDER}/{name} is damaged. It was left as it is.")
    return data, raw


def save_file(root: Path, name: str, data) -> bytes:
    """Write a file in `.bregma`, which is made if needed. The caller holds the lock."""
    folder = Path(root) / FOLDER
    if not _check_folder(folder):
        folder.mkdir(exist_ok=True)
    raw = dumps(data)
    if len(raw) > MAX_JSON:
        raise Damaged(f"{FOLDER}/{name} would be too large and was left as it is.")
    with open_dir(folder) as fd:
        try:
            mode = stat.S_IMODE(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode)
        except FileNotFoundError:
            mode = 0o644
        write_atomic(fd, name, raw, mode)
    return raw


def _load(root: Path) -> dict:
    data, raw = load_file(root, SETTINGS)
    if raw is None:
        return {}
    if not isinstance(data, dict):
        raise Damaged(f"{NAMED} is damaged. It was left as it is.")
    return data


def read_settings(root: Path) -> tuple[dict, str | None]:
    """The settings, or empty ones with a sentence about why."""
    try:
        return _load(root), None
    except Damaged as err:
        return {}, str(err)


def update_settings(root: Path, change: Callable[[dict], None]) -> dict:
    """Read, change and write the settings under the lock. Keys `change` leaves alone are kept."""
    with lock(root):
        data = _load(root)
        change(data)
        save_file(root, SETTINGS, data)
    return data

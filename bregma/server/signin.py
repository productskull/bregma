"""Sign-in that survives a restart (carried over from v1).

The browser holds one cookie: `v1.<issued>.<id>.<mac>`, where mac is an HMAC-SHA256 under the
workspace's secret on this computer (`web-secret` in its state folder, mode 600, made on first
use). There is no session table: a cookie is good while its mac checks out and it is younger than
30 days. `bregma sign-out` writes a new secret, which ends every cookie and sign-in link at once;
a running server notices on the next request. The form token is a second HMAC of the cookie's id.

A sign-in link (`/login?token=...`) is signed, bound to one running server (its port and
per-process id), good for two minutes and works once. Before making one for a server that already
runs, the CLI challenges it (`/hello`), so a program squatting on the port never receives a link.

Cookies are not separated by port, so the cookie is HttpOnly, SameSite=Strict, named per
workspace, and requests the browser marks as coming from another site or port are refused.
"""

import base64
import errno
import hashlib
import hmac
import os
import secrets
import time
from pathlib import Path

from .. import store

COOKIE = "bregma_session"  # the prefix: each workspace's cookie adds a hash of its folder
SECRET_FILE = "web-secret"
MAX_AGE = 30 * 24 * 3600  # seconds a cookie stays good
LINK_TTL = 120  # seconds a link made by `bregma open` stays good
SKEW = 60  # seconds a clock may run ahead
OWN_SITES = (None, "same-origin", "none")  # Sec-Fetch-Site values for Bregma's own pages or the person


def cookie_name(root: Path) -> str:
    """One cookie name per workspace, so two servers on 127.0.0.1 never overwrite each other's."""
    digest = hashlib.sha256(str(Path(root).resolve()).encode("utf-8")).hexdigest()[:12]
    return f"{COOKIE}_{digest}"


def own_request(headers) -> bool:
    """The browser says this request came from Bregma's own pages, or from the person (address bar,
    bookmark, a program opening the browser). Absent metadata (an older browser, a script) counts
    as own: every post still needs a good Origin and the form token."""
    site = headers.get("sec-fetch-site")
    return site in OWN_SITES


def other_origin(method: str, headers) -> bool:
    """A request to refuse. Cookies are not separated by port, so a page on another local port is
    same-site and the browser attaches the cookie: every same-site request is refused. A
    cross-site request carries no SameSite=Strict cookie; only a top-level GET navigation (a link
    a person clicks) may pass, and it lands on the not-signed-in page or a page the other site
    cannot read."""
    if own_request(headers):
        return False
    if headers.get("sec-fetch-site") != "cross-site":
        return True
    return method != "GET" or headers.get("sec-fetch-mode") != "navigate"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _mac(key: bytes, *parts: str) -> str:
    return _b64(hmac.new(key, "|".join(parts).encode("utf-8"), hashlib.sha256).digest())


def _write_secret(path: Path) -> bytes:
    """A new secret, written whole, owner-only, never through a symlink."""
    key = secrets.token_bytes(32)
    with store.open_dir(path.parent) as fd:
        store.write_atomic(fd, path.name, (key.hex() + "\n").encode("ascii"))
    return key


class Secret:
    """The workspace's secret, read again whenever the file changes (a rotation, a deletion)."""

    def __init__(self, state: Path):
        self.path = Path(state) / SECRET_FILE
        self._stamp: tuple | None = None
        self._key = b""

    def key(self) -> bytes:
        try:
            st = os.stat(self.path, follow_symlinks=False)
        except FileNotFoundError:
            self._key, st = _write_secret(self.path), os.stat(self.path, follow_symlinks=False)
            self._stamp = (st.st_ino, st.st_mtime_ns, st.st_size, st.st_mode)
            return self._key
        stamp = (st.st_ino, st.st_mtime_ns, st.st_size, st.st_mode)
        if stamp != self._stamp:
            self._key = read(self.path)
            self._stamp = stamp
        return self._key


def read(path: Path) -> bytes:
    """The secret in `path`. A symlink, a file others can read, or a damaged value is replaced
    by a new secret (which signs every browser out) rather than trusted."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return _write_secret(path)
    except OSError as err:
        if err.errno != errno.ELOOP:  # anything but a symlink is a real error
            raise
        path.unlink(missing_ok=True)
        return _write_secret(path)
    with os.fdopen(fd, "r", encoding="ascii", errors="replace") as f:
        mode = os.fstat(f.fileno()).st_mode & 0o077
        text = f.read(200).strip()
    try:
        key = bytes.fromhex(text)
    except ValueError:
        key = b""
    if mode or len(key) < 32:
        return _write_secret(path)
    return key


def rotate(state: Path) -> None:
    """`bregma sign-out`: a new secret. Every cookie and sign-in link stops working."""
    _write_secret(Path(state) / SECRET_FILE)


def _number(text: str) -> bool:
    return text.isascii() and text.isdigit()


def new_cookie(key: bytes, now: float | None = None) -> str:
    issued, sid = str(int(now if now is not None else time.time())), secrets.token_urlsafe(18)
    return f"v1.{issued}.{sid}.{_mac(key, 'session', issued, sid)}"


def session_id(key: bytes, value: str | None, now: float | None = None) -> str | None:
    """The cookie's id when it is genuine and in date, else None."""
    if not value or len(value) > 200:
        return None
    parts = value.split(".")
    if len(parts) != 4 or parts[0] != "v1" or not _number(parts[1]):
        return None
    _, issued, sid, mac = parts
    if not hmac.compare_digest(mac.encode(), _mac(key, "session", issued, sid).encode()):
        return None
    now = now if now is not None else time.time()
    if not (now - MAX_AGE < int(issued) <= now + SKEW):
        return None
    return sid


def csrf(key: bytes, sid: str) -> str:
    return _mac(key, "csrf", sid)


def hello(key: bytes, challenge: str, port: int, server: str) -> str:
    """The answer to the CLI's challenge: only the server with the secret, this port and this
    per-process id can give it."""
    return _mac(key, "hello", challenge, str(port), server)


def new_link(key: bytes, port: int, server: str, now: float | None = None) -> str:
    """A sign-in token for the server already running on `port` with id `server` (two minutes,
    once). Another port or a restarted server refuses it."""
    expires = str(int(now if now is not None else time.time()) + LINK_TTL)
    nonce = secrets.token_urlsafe(18)
    return f"{nonce}.{expires}.{_mac(key, 'signin', nonce, expires, str(port), server)}"


class Links:
    """Sign-in links for one server process: its port and id, and the nonces already used, kept
    until they expire. A restart has a new id, so a link used before it cannot be used again."""

    def __init__(self, port: int, server: str | None = None):
        self.port, self.server = port, server or secrets.token_urlsafe(12)
        self.used: dict[str, int] = {}

    def accept(self, key: bytes, token: str, now: float | None = None) -> bool:
        parts = token.split(".") if token and len(token) <= 200 else []
        if len(parts) != 3 or not _number(parts[1]):
            return False
        nonce, expires, mac = parts
        want = _mac(key, "signin", nonce, expires, str(self.port), self.server)
        if not hmac.compare_digest(mac.encode(), want.encode()):
            return False
        now = int(now if now is not None else time.time())
        if not (now <= int(expires) <= now + LINK_TTL + SKEW):
            return False
        self.used = {n: e for n, e in self.used.items() if e >= now}
        if nonce in self.used:
            return False
        self.used[nonce] = int(expires)
        return True

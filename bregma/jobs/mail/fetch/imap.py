"""A mailbox over IMAP. It is opened read-only and only ever asked: nothing in it changes."""

import datetime as dt
import imaplib
import re
import ssl
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from . import parse
from .hand import TRIES, Hand
from .settings import Imap, Problem, password

SECONDS = 30
BATCH = 50
LARGE = 10 * 1024 * 1024
PART = 1024 * 1024
BACK = dt.timedelta(days=3)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
HEAD = "(UID RFC822.SIZE INTERNALDATE BODY.PEEK[HEADER.FIELDS (MESSAGE-ID)])"


def _words(err: Exception, secret: str = "") -> str:
    said = str(err)
    return parse.short(said.replace(secret, "...") if secret else said) or "no reason given"


def _connect(box: Imap) -> imaplib.IMAP4:
    context = ssl.create_default_context()
    if box.security == "tls":
        return imaplib.IMAP4_SSL(box.host, box.port, ssl_context=context, timeout=SECONDS)
    conn = imaplib.IMAP4(box.host, box.port, timeout=SECONDS)
    if box.security == "starttls":
        try:
            conn.starttls(ssl_context=context)
        except BaseException:
            _leave(conn)
            raise
    return conn


def _leave(conn: imaplib.IMAP4) -> None:
    with suppress(Exception):
        conn.logout()


def _sign_in(conn: imaplib.IMAP4, box: Imap, secret: str) -> None:
    try:
        if secret.isascii():
            conn.login(_quoted(box.user), secret)
        else:
            conn.authenticate("PLAIN", lambda _: f"\0{box.user}\0{secret}".encode())
    except imaplib.IMAP4.abort:
        raise
    except imaplib.IMAP4.error as err:
        words = f"The mailbox did not accept the sign-in: {_words(err, secret)}"
        raise Problem("refused", words) from None


@contextmanager
def signed_in(box: Imap, root: Path) -> Iterator[imaplib.IMAP4]:
    """The mailbox, and every fault of the line as a Problem."""
    secret = password(box, root)
    try:
        conn = _connect(box)
        try:
            _sign_in(conn, box, secret)
            yield conn
        finally:
            _leave(conn)
    except ssl.SSLCertVerificationError as err:
        words = f"The certificate of {box.host} is not trusted: {err.verify_message}"
        raise Problem("certificate", parse.short(words)) from None
    except imaplib.IMAP4.abort as err:
        raise Problem("offline", f"The connection to {box.host} broke: {_words(err, secret)}") from None
    except imaplib.IMAP4.error as err:
        raise Problem("failed", f"{box.host} answered: {_words(err, secret)}") from None


def _quoted(words: str) -> str:
    escaped = words.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _open(conn: imaplib.IMAP4, name: str) -> str:
    """Opens a folder read-only and returns its UIDVALIDITY."""
    answer, _ = conn.select(_quoted(name), readonly=True)
    if answer != "OK":
        raise Problem("missing", f"The mailbox has no folder {name}.")
    _, found = conn.response("UIDVALIDITY")
    return found[0].decode("ascii", "replace") if found and found[0] else ""


def _search(conn: imaplib.IMAP4, *asked: str) -> list[int]:
    answer, data = conn.uid("SEARCH", *asked)
    if answer != "OK":
        raise imaplib.IMAP4.error("the search was refused")
    return sorted({int(n) for line in data if line for n in line.split() if n.isdigit()})


def _since(day: dt.date) -> tuple[str, str]:
    return "SINCE", f"{day.day}-{MONTHS[day.month - 1]}-{day.year}"


def _answers(data: list) -> Iterator[tuple[int, bytes, bytes]]:
    """(UID, what was said, the content) for each mail in the answer to a FETCH."""
    said, content = b"", b""
    for item in data:
        if isinstance(item, tuple):
            said, content = said + item[0] + b" ", item[1]
            continue
        said += item or b""  # a server may name the UID after the content
        if uid := re.search(rb"\bUID (\d+)", said):
            yield int(uid[1]), said, content
        said, content = b"", b""


def _fetch(conn: imaplib.IMAP4, uids: list[int], what: str) -> dict[int, tuple[bytes, bytes]]:
    answer, data = conn.uid("FETCH", ",".join(map(str, uids)), what)
    if answer != "OK":
        raise imaplib.IMAP4.error("a mail could not be loaded")
    return {uid: (said, content) for uid, said, content in _answers(data) if uid in uids}


def _received(said: bytes) -> dt.datetime:
    with suppress(ValueError, OverflowError, TypeError):
        if found := imaplib.Internaldate2tuple(said):
            return dt.datetime.fromtimestamp(time.mktime(found)).astimezone()
    return dt.datetime.now().astimezone()


def _one(conn: imaplib.IMAP4, hand: Hand, uid: int, said: bytes, head: bytes) -> bool:
    """False when this mail cannot be read."""
    found = re.search(rb"(?i)^message-id:(.*)", head, re.DOTALL | re.MULTILINE)
    if found and hand.known(parse.message_id(found[1].decode("ascii", "replace"))):
        return True
    size = re.search(rb"RFC822\.SIZE (\d+)", said)
    large = bool(size and int(size[1]) > LARGE)
    try:
        content = _fetch(conn, [uid], f"(UID BODY.PEEK[]<0.{PART}>)" if large else "(UID BODY.PEEK[])")
    except imaplib.IMAP4.abort:
        raise
    except imaplib.IMAP4.error:
        return False
    if uid not in content:
        return True  # it was removed a moment ago
    return hand.take(content[uid][1], _received(said), partial=large)


def _all(conn: imaplib.IMAP4, hand: Hand, uids: list[int], label: str, seen: dict, moves: bool) -> None:
    failed = seen.setdefault("failed", {})
    for at in range(0, len(uids), BATCH):
        batch = uids[at : at + BATCH]
        heads = _fetch(conn, batch, HEAD)
        for uid in batch:
            key = str(uid)
            if uid not in heads or _one(conn, hand, uid, *heads[uid]):
                failed.pop(key, None)
            else:
                failed[key] = min(failed.get(key, 0) + 1, TRIES)
                hand.unreadable(f"mail {uid} in {label}", failed[key])
            if moves:
                seen["uid"] = max(seen.get("uid", 0), uid)
        hand.save()


def fetch(box: Imap, root: Path, seen: dict, hand: Hand, start: dt.date, since: dt.date | None) -> None:
    today = dt.date.today()
    with signed_in(box, root) as conn:
        for name in box.folders:
            validity = _open(conn, name)
            mine = seen.setdefault(name, {})
            if mine.get("validity") != validity:
                # new numbers: go back a little from the last time everything was fetched
                last = dt.date.fromisoformat(mine["ok"]) - BACK if mine.get("ok") else start
                mine.clear()
                mine |= {"validity": validity, "from": max(last, start).isoformat()}
            if since:
                _all(conn, hand, _search(conn, *_since(since)), name, mine, moves=False)
                continue
            again = [int(uid) for uid, tries in mine.get("failed", {}).items() if tries < TRIES]
            if again:
                _all(conn, hand, sorted(again), name, mine, moves=False)
            _all(conn, hand, _waiting(conn, mine), name, mine, moves=True)
            mine["ok"] = today.isoformat()
            hand.save()


def _waiting(conn: imaplib.IMAP4, seen: dict) -> list[int]:
    """The new mails. Until a first run got to its end, and until there is a mark, the day counts too."""
    mark = seen.get("uid", 0)
    asked = ["UID", f"{mark + 1}:*"] if mark else []
    if not mark or "ok" not in seen:
        asked += _since(dt.date.fromisoformat(seen["from"]))
    # with nothing new the server answers with its last mail, which is not above the mark
    return [uid for uid in _search(conn, *asked) if uid > mark]


def check(box: Imap, root: Path, seen: dict, start: dt.date) -> list[str]:
    """Signs in and looks. Changes nothing, here or there."""
    lines = []
    with signed_in(box, root) as conn:
        for name in box.folders:
            validity = _open(conn, name)
            mine = dict(seen.get(name, {}))
            if mine.get("validity") != validity:
                last = dt.date.fromisoformat(mine["ok"]) - BACK if mine.get("ok") else start
                mine = {"from": max(last, start).isoformat()}
            lines.append(f"{name}: {len(_waiting(conn, mine))} waiting")
        _, data = conn.list()
        names = [found for item in data if (found := _name(item))]
    return [*lines, f"folders there: {', '.join(names)}"]


def _name(item) -> str:
    if isinstance(item, tuple):
        return parse.short(item[1].decode("utf-8", "replace"))
    found = re.search(rb'\) (?:"(?:[^"\\]|\\.)*"|NIL) (?:"((?:[^"\\]|\\.)*)"|(\S+))\s*$', item or b"")
    return parse.short((found[1] or found[2]).decode("utf-8", "replace")) if found else ""

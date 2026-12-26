"""The bytes of a mail become the content of its file. Every kind of mailbox uses this."""

import datetime as dt
import email
import hashlib
import json
import re
from collections.abc import Iterator
from email.errors import HeaderParseError
from email.header import decode_header
from email.message import Message
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

from .. import source, text

MAX_TEXT = 200_000
MAX_HTML = 2_000_000
MAX_LINE = 2_000
MAX_IDS = 10_000
MAX_NAMES = 50
KEPT_HEADERS = ("List-Unsubscribe", "List-Id", "Auto-Submitted", "Precedence")
_KEPT = {name.casefold() for name in KEPT_HEADERS}
HIDDEN = ("script", "style", "head", "title", "template")
BLOCKS = {
    "address", "article", "blockquote", "br", "dd", "div", "dl", "dt", "fieldset", "footer", "form",
    "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main", "ol", "p", "pre", "section",
    "table", "tr", "ul",
}  # fmt: skip


class _Words(HTMLParser):
    """HTML as plain lines: the mail job looks for quoted history line by line."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = ""

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.hidden = ""  # a head that was never closed
        elif not self.hidden and tag in HIDDEN:
            self.hidden = tag
        elif tag in BLOCKS:
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        if tag in BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = ""
        elif tag in BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(re.sub(r"\s+", " ", data))


def from_html(html: str) -> str:
    words = _Words()
    words.feed(html[:MAX_HTML])
    words.close()
    lines = [" ".join(line.split()) for line in "".join(words.parts).split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def decode(raw: bytes, charset: str | None) -> str:
    """Never raises. A name that is unknown or wrong gives way to UTF-8."""
    for name in (charset, "utf-8"):
        try:
            if name:
                return raw.decode(name)
        except (LookupError, ValueError):
            continue
    try:
        return raw.decode(charset or "utf-8", "replace")
    except (LookupError, ValueError):
        return raw.decode("utf-8", "replace")


def _safe(words: str, limit: int) -> str:
    return words[:limit].encode("utf-8", "replace").decode("utf-8")


def header(value, limit: int = MAX_LINE) -> str:
    """A header as one line of text."""
    if value is None:
        return ""
    try:
        parts = decode_header(value)
    except (HeaderParseError, ValueError):
        parts = [(str(value), None)]
    out = "".join(p if isinstance(p, str) else decode(p, charset) for p, charset in parts)
    return _safe(" ".join(out.split()), limit)


def _parts(message: Message) -> Iterator[Message]:
    """The leaves. An attached mail is one of them, what is in it is not looked at."""
    if message.get_content_maintype() == "multipart" and message.is_multipart():
        for part in message.get_payload():
            yield from _parts(part)
    else:
        yield message


def _attached_name(part: Message) -> str:
    if part.get_content_type() == "message/rfc822":
        inner = part.get_payload()
        subject = header(inner[0].get("Subject")) if isinstance(inner, list) and inner else ""
        return subject or header(part.get_filename()) or "mail"
    name = header(part.get_filename())
    if part.get_content_disposition() == "attachment":
        return name
    # some programs send a document as "inline"; pictures in a signature are no attachment
    return name if part.get_content_maintype() != "image" else ""


def _text(part: Message) -> str:
    raw = part.get_payload(decode=True) or b""
    found = decode(raw, part.get_content_charset())
    if part.get_content_type() == "text/html":
        return from_html(found)
    return found.replace("\r\n", "\n").replace("\0", "").strip()


def _body(parts: list[Message]) -> str:
    for named in (False, True):  # a text with a file name only when there is no other
        for kind in ("text/plain", "text/html"):
            for part in parts:
                if (
                    part.get_content_type() == kind
                    and part.get_content_disposition() != "attachment"
                    and bool(part.get_filename()) == named
                    and (found := _text(part))
                ):
                    return _safe(found, MAX_TEXT)
    return ""


def _when(value, received: dt.datetime) -> dt.datetime:
    """In this machine's time zone, so that the folder is the day the person saw it."""
    try:
        when = parsedate_to_datetime(str(value))
        return (when if when.tzinfo else when.replace(tzinfo=dt.UTC)).astimezone()
    except (TypeError, ValueError, OverflowError, OSError, IndexError):
        return received.astimezone()


def message_id(value) -> str:
    return "".join(str(value or "").split())[:MAX_LINE]


def file_name(mid: str) -> str:
    return hashlib.sha256(mid.encode("utf-8", "replace")).hexdigest()[:16] + ".json"


def from_mail(raw: bytes, received: dt.datetime, box: str, partial: bool = False) -> dict:
    message = email.message_from_bytes(raw)
    if not message.keys():
        raise ValueError("this is not a mail")
    parts = list(_parts(message))
    names = [name for part in parts if (name := _attached_name(part))][:MAX_NAMES]
    record = {
        "message_id": _safe(message_id(message.get("Message-ID")), MAX_LINE)
        or f"no-id-{hashlib.sha256(raw).hexdigest()[:24]}",
        "date": _when(message.get("Date"), received).isoformat(),
        "from": header(message.get("From")),
        "to": header(message.get("To")),
        "subject": header(message.get("Subject")),
        "body_text": _body(parts),
        "has_attachments": bool(names),
        "attachment_names": names,
        "in_reply_to": header(message.get("In-Reply-To"), MAX_IDS),
        "references": header(message.get("References"), MAX_IDS),
        "headers": {name: header(message.get(name), 500) for name in KEPT_HEADERS if message.get(name)},
        "fetched_by": box,
    }
    return record | ({"partial": True} if partial else {})


def from_json(raw: bytes, received: dt.datetime, box: str) -> dict:
    """A file that another program wrote in the shape of docs/MAIL.md, section 2."""
    mail = source.parse(raw, received.astimezone().date())
    if not (mail.sender or mail.subject or mail.body):
        raise ValueError("this is not a mail")
    data = json.loads(raw.decode("utf-8-sig", "replace"))
    to = data.get("to")
    ids = " ".join(mail.reply_to_ids)
    return {
        "message_id": _safe(message_id(mail.message_id), MAX_LINE),
        "date": mail.when.astimezone().isoformat(),
        "from": _safe(" ".join(mail.sender.split()), MAX_LINE),
        "to": _safe(" ".join(to.split()), MAX_LINE) if isinstance(to, str) else "",
        "subject": _safe(" ".join(mail.subject.split()), MAX_LINE),
        "body_text": _safe(mail.body, MAX_TEXT),
        "has_attachments": bool(mail.attachments),
        "attachment_names": [_safe(name, MAX_LINE) for name in mail.attachments],
        "in_reply_to": "",
        "references": _safe(ids, MAX_IDS),
        "headers": {k: _safe(v, 500) for k, v in mail.headers.items() if k in _KEPT},
        "fetched_by": box,
    }


def short(words) -> str:
    """What a server or a mail says, for a report."""
    return text.clean(words, 200)

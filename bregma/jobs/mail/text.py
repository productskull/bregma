"""Small handling of mail text: cleaning, subjects, quoted history, names."""

import hashlib
import re
import unicodedata
from email.utils import parseaddr

BODY_LIMIT = 6000
TITLE_LIMIT = 120
SUMMARY_LIMIT = 600

_URL = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>()\[\]`\"]+")
_LINK = re.compile(r"!?\[([^\]]*)\]\(([^)\s]*)[^)]*\)")
_MARKER = re.compile(r"\[mail [0-9a-f]{8}\]")


def clean(text: str, limit: int) -> str:
    """One line of outside text that is safe to put into a task."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in str(text))
    text = _MARKER.sub("", _LINK.sub(r"\1 \2", text))
    text = re.sub(r"-{3,}", "-", text).replace("`", "'").replace("<", "(").replace(">", ")")
    text = " ".join(text.split())[:limit].rstrip()
    return _URL.sub(lambda m: f"`{m[0]}`", text)


def mail_hash(message_id: str) -> str:
    return hashlib.md5(message_id.encode("utf-8", "replace"), usedforsecurity=False).hexdigest()[:8]


def marker(message_id: str) -> str:
    return f"[mail {mail_hash(message_id)}]"


def address(sender: str) -> str:
    return parseaddr(sender)[1].casefold() or sender.strip().casefold()


def domain(sender: str) -> str:
    return address(sender).rpartition("@")[2]


_PREFIX = re.compile(
    r"^\s*(?:(?P<word>re|aw|antw|antwort|fwd?|wg)\s*(?:\[\d+\])?\s*:"
    r"|\[[^\]]{0,30}(?:#|ticket)[^\]]{0,30}\]\s*[:\-]?"
    r"|(?:ticket|case)\s*#?\s*\d[\w-]*\s*[:\-]"
    r"|#\d+\s*[:\-])\s*",
    re.IGNORECASE,
)


def split_subject(subject: str) -> tuple[list[str], str]:
    """The reply and forward words in front, and the subject without them."""
    words, rest = [], subject or ""
    while match := _PREFIX.match(rest):
        if match["word"]:
            words.append(match["word"].casefold())
        rest = rest[match.end() :]
    return words, " ".join(rest.split())


_DAY = re.compile(r"\b(?:\d{1,2}\.\d{1,2}\.(?:\d{4}|\d{2})?|\d{4}-\d{2}-\d{2})(?!\d)")


def normal_subject(subject: str) -> str:
    """For comparing: a reminder often repeats its subject with the day of sending in it."""
    return " ".join(_DAY.sub(" ", split_subject(subject)[1]).split()).casefold()


def is_forward(subject: str) -> bool:
    return any(w in ("fw", "fwd", "wg") for w in split_subject(subject)[0])


def is_reply_or_forward(subject: str) -> bool:
    return bool(split_subject(subject)[0])


def slug(subject: str, limit: int = 40) -> str:
    text = split_subject(subject)[1].casefold()
    for old, new in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(old, new)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    out = ""
    for word in re.findall(r"[a-z0-9]+", text):
        if len(out) + len(word) >= limit:
            break
        out = f"{out}-{word}" if out else word
    return out or "mail"


_CUT = [
    re.compile(r"^[ \t]*On\b[^\n]{0,200}(?:\n[^\n]{0,100})?\bwrote:[ \t]*$", re.MULTILINE),
    re.compile(r"^[ \t]*Am\b[^\n]{0,200}(?:\n[^\n]{0,100})?\bschrieb\b[^\n]{0,100}:[ \t]*$", re.MULTILINE),
    re.compile(r"^[ \t]*-{3,} ?(?:Original Message|Ursprüngliche Nachricht) ?-{3,}", re.MULTILINE | re.I),
    re.compile(
        r"^[ \t]*\*?(?:Von|From):\*?[ \t][^\n]*\n(?:[^\n]*\n){0,3}?"
        r"[ \t]*\*?(?:Gesendet|Sent|Datum|Date|An|To|Betreff|Subject):",
        re.MULTILINE,
    ),
]


def own_words(subject: str, body: str) -> str:
    """The body without quoted history, cut to the limit. A forward is never cut."""
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n")
    if not is_forward(subject):
        starts = [m.start() for rule in _CUT if (m := rule.search(body))]
        if starts:
            kept = body[: min(starts)].strip()
            if len("".join(kept.split())) >= 40:
                body = kept
    return body.strip()[:BODY_LIMIT]

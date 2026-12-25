"""The mails another program fetched: one JSON file each, in folders named by day."""

import datetime as dt
import hashlib
import json
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from pathlib import Path

MAX_FILE = 5 * 1024 * 1024


@dataclass
class Mail:
    message_id: str
    when: dt.datetime  # aware
    day: dt.date  # the day as the mail says it
    sender: str
    subject: str
    body: str
    reply_to_ids: list[str] = field(default_factory=list)
    headers: dict[str, str] = field(default_factory=dict)
    attachments: list[str] = field(default_factory=list)


def _date(value, folder: dt.date) -> tuple[dt.datetime, dt.date]:
    when = None
    if isinstance(value, str):
        try:
            when = dt.datetime.fromisoformat(value.strip())
        except ValueError:
            try:
                when = parsedate_to_datetime(value)
            except (ValueError, TypeError):
                when = None
    if when is None:
        when = dt.datetime.combine(folder, dt.time())
    day = when.date()
    return (when if when.tzinfo else when.replace(tzinfo=dt.UTC)), day


def _ids(value) -> list[str]:
    if isinstance(value, str):
        value = value.split()
    return [v.strip() for v in value if isinstance(v, str) and v.strip()] if isinstance(value, list) else []


def _names(value) -> list[str]:
    return [v for v in value if isinstance(v, str) and v.strip()][:20] if isinstance(value, list) else []


def _headers(value) -> dict[str, str]:
    if isinstance(value, dict):
        pairs = value.items()
    elif isinstance(value, list):
        pairs = [
            (v.get("name"), v.get("value")) if isinstance(v, dict) else tuple(v[:2])
            for v in value
            if isinstance(v, dict) or (isinstance(v, list) and len(v) >= 2)
        ]
    else:
        return {}
    return {k.casefold(): str(v) for k, v in pairs if isinstance(k, str)}


def parse(raw: bytes, folder: dt.date) -> Mail:
    data = json.loads(raw.decode("utf-8-sig", "replace"))
    if not isinstance(data, dict):
        raise ValueError("not an object")
    text = {k: data.get(k) if isinstance(data.get(k), str) else "" for k in ("from", "subject", "body_text")}
    when, day = _date(data.get("date"), folder)
    message_id = data.get("message_id")
    if not isinstance(message_id, str) or not message_id.strip():
        seed = "\n".join((str(data.get("date")), *text.values()))
        message_id = "no-id-" + hashlib.sha256(seed.encode("utf-8", "replace")).hexdigest()[:24]
    return Mail(
        message_id=message_id.strip(),
        when=when,
        day=day,
        sender=text["from"],
        subject=text["subject"],
        body=text["body_text"],
        reply_to_ids=_ids(data.get("in_reply_to")) + _ids(data.get("references")),
        headers=_headers(data.get("headers")),
        attachments=_names(data.get("attachment_names")),
    )


def read(source: Path, since: dt.date, until: dt.date | None = None) -> tuple[list[Mail], list[str]]:
    """Mails from `since` on in time order, and the names of files that could not be read."""
    if not source.is_dir():
        raise FileNotFoundError(f"the mail folder {source.name} does not exist")
    mails, bad = [], []
    for folder in sorted(source.iterdir()):
        try:
            day = dt.date.fromisoformat(folder.name)
        except ValueError:
            continue
        # a day of slack: the folder and the mail's own date may differ by a time zone
        if day < since - dt.timedelta(days=2) or not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            try:
                real = path.resolve(strict=True)
                if not real.is_relative_to(source) or not real.is_file() or real.stat().st_size > MAX_FILE:
                    raise ValueError
                mail = parse(real.read_bytes(), day)
            except (OSError, ValueError, RecursionError):
                bad.append(f"{folder.name}/{path.name}")
                continue
            if mail.day >= since and (until is None or mail.day <= until):
                mails.append(mail)
    mails.sort(key=lambda m: (m.when, m.message_id))
    return mails, bad

"""The `mail` part of `.bregma/workspace.json`, the person's rules and prompt text."""

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

from ... import store
from . import Stop

MODEL = "claude-haiku-5-5"
EFFORTS = ("low", "medium", "high", "xhigh", "max")


@dataclass
class Config:
    source: Path
    decisions: Path
    start: dt.date
    model: str = MODEL
    effort: str = "low"
    prefix: str = "mail"
    prices: dict | None = None  # {"in": per million tokens, "out": ...}
    rules: dict = field(default_factory=lambda: {"leave_out": [], "always_read": []})
    reader: str = ""  # the person's own prompt text
    fetch: object = None  # as written; read by the fetch package when it is needed


def inside(root: Path, given, name: str) -> Path:
    if not isinstance(given, str) or not given.strip() or Path(given).is_absolute():
        raise Stop(f"mail.{name} must be a folder inside the workspace.")
    real = (root / given).resolve()
    if real == root or not real.is_relative_to(root):
        raise Stop(f"mail.{name} must stay inside the workspace.")
    return real


def _day(value, name: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Stop(f"mail.{name} must be a date like 2026-12-01.") from None


def _own_file(root: Path, name: str) -> bytes | None:
    path = root / store.FOLDER / "mail" / name
    if not path.exists():
        return None
    if not path.resolve().is_relative_to(root):
        raise Stop(f".bregma/mail/{name} leads outside the workspace.")
    try:
        return path.read_bytes()[: store.MAX_JSON + 1]
    except OSError:
        raise Stop(f".bregma/mail/{name} cannot be read.") from None


def _rules(root: Path) -> dict:
    raw = _own_file(root, "rules.json")
    out = {"leave_out": [], "always_read": []}
    if raw is None:
        return out
    try:
        data = store.loads(raw)
        for key in out:
            for entry in data.get(key, []):
                wanted = {k: v for k, v in entry.items() if k in ("from", "subject")}
                if not wanted or not all(isinstance(v, str) and v.strip() for v in wanted.values()):
                    raise ValueError
                out[key].append({**wanted, "why": str(entry.get("why", ""))})
    except (ValueError, AttributeError, TypeError):
        raise Stop(".bregma/mail/rules.json is not understood. Nothing was done.") from None
    return out


def load(root: Path) -> Config:
    data, damaged = store.read_settings(root)
    if damaged:
        raise Stop(damaged)
    mail = data.get("mail")
    if not isinstance(mail, dict):
        raise Stop("There are no mail settings in .bregma/workspace.json.")
    if "start" not in mail:
        raise Stop("mail.start is required, for example 2026-12-01.")
    config = Config(
        source=inside(root, mail.get("source", "mail/raw"), "source"),
        decisions=inside(root, mail.get("decisions", "mail/decisions"), "decisions"),
        start=_day(mail["start"], "start"),
        rules=_rules(root),
        reader=(_own_file(root, "prompt.md") or b"").decode("utf-8", "replace").strip(),
    )
    config.model = str(mail.get("model") or MODEL)
    config.effort = str(mail.get("effort") or "low")
    if config.effort not in EFFORTS:
        raise Stop(f"mail.effort must be one of {', '.join(EFFORTS)}.")
    config.prefix = str(mail.get("name_prefix") or "mail")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,19}", config.prefix):
        raise Stop("mail.name_prefix takes small letters, digits and hyphens.")
    config.fetch = mail.get("fetch")
    prices = mail.get("prices")
    if isinstance(prices, dict) and all(isinstance(prices.get(k), int | float) for k in ("in", "out")):
        config.prices = prices
    return config

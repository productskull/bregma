"""Saved views: `.bregma/views.json`, with five that come with the app."""

import copy
import re
from pathlib import Path

from .. import store
from .errors import Changed, Invalid
from .files import digest
from .model import PRIORITIES, STATUSES

NAME = "views.json"
LIMIT = 30
FRESH = "default"  # the version while there is no file
ID = re.compile(r"[a-z0-9-]{1,40}")
CHOICES = {
    "layout": ("list", "board"),
    "group": ("none", "priority", "status", "project", "person", "due", "tag"),
    "lanes": ("none", "priority", "project", "person", "tag"),
    "sort": ("order", "due", "title", "newest"),
}
SHOW = ("status", "priority", "due", "project", "person", "waiting_on", "tag", "checks")
FOCUS = (None, "today", "week", "triage")
LISTS = {
    "status": STATUSES,
    "priority": PRIORITIES,
    "project": None,
    "person": None,
    "waiting_on": None,
    "tag": None,
    "due": ("overdue", "today", "7days", "later", "none"),
}
NO_FILTERS = {"text": "", "focus": None, **{key: [] for key in LISTS}}
BASE = {"layout": "list", "group": "priority", "lanes": "none", "sort": "order"}
SHOWN = ["due", "project", "waiting_on", "tag"]


def _view(key: str, name: str, filters: dict | None = None, show=SHOWN, **how) -> dict:
    return {
        "id": key,
        "name": name,
        "filters": {**copy.deepcopy(NO_FILTERS), **(filters or {})},
        **BASE,
        **how,
        "show": list(show),
    }


def defaults() -> list[dict]:
    return [
        _view("triage", "Triage", {"focus": "triage"}, group="none", sort="due"),
        _view("today", "Today", {"focus": "today"}, ["status", *SHOWN]),
        _view("week", "This week", {"focus": "week"}, layout="board", lanes="priority"),
        _view("waiting", "Waiting", {"status": ["waiting"]}, group="none", sort="due"),
        _view("all", "All"),
    ]


def _strings(value, allowed, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > 100:
        raise Invalid(f"{label} must be a list.")
    for item in value:
        if not isinstance(item, str) or len(item) > 500 or (allowed and item not in allowed):
            raise Invalid(f"{label} holds a value that is not one of its choices.")
    return list(value)


def _one(view) -> dict:
    if not isinstance(view, dict):
        raise Invalid("A view must be an object.")
    unknown = set(view) - {"id", "name", "filters", "show", *CHOICES}
    if unknown:
        raise Invalid("A view holds a setting that is not known.")
    key, name = view.get("id"), view.get("name")
    if not isinstance(key, str) or not ID.fullmatch(key):
        raise Invalid("A view's id is 1 to 40 of a to z, 0 to 9 and hyphens.")
    if (
        not isinstance(name, str)
        or not 1 <= len(name) <= 40
        or not name.strip()
        or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in name)
    ):
        raise Invalid("A view's name is 1 to 40 characters.")
    filters = view.get("filters", {})
    if not isinstance(filters, dict) or set(filters) - set(NO_FILTERS):
        raise Invalid("A view's filters hold something that is not a filter.")
    filters = {**copy.deepcopy(NO_FILTERS), **filters}
    text = filters["text"]
    if not isinstance(text, str) or len(text) > 200 or any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        raise Invalid("The text filter is at most 200 characters.")
    if filters["focus"] not in FOCUS:
        raise Invalid("focus must be today, week, triage or null.")
    for field, allowed in LISTS.items():
        filters[field] = _strings(filters[field], allowed, field)
    out = {"id": key, "name": name, "filters": filters}
    for field, allowed in CHOICES.items():
        out[field] = view.get(field, BASE[field])
        if out[field] not in allowed:
            raise Invalid(f"{field} must be one of {', '.join(allowed)}.")
    show = _strings(view.get("show", SHOWN), SHOW, "show")
    out["show"] = list(dict.fromkeys(show))
    return out


def validate(views) -> list[dict]:
    if not isinstance(views, list) or len(views) > LIMIT:
        raise Invalid(f"There can be at most {LIMIT} views.")
    out = [_one(v) for v in views]
    if len({v["id"] for v in out}) != len(out):
        raise Invalid("Two views have the same id.")
    return out


def _stored(root: Path) -> tuple[dict | None, str, list[dict]]:
    """(file content, version, views). Raises Damaged for a file that cannot be used."""
    data, raw = store.load_file(root, NAME)
    if raw is None:
        return None, FRESH, defaults()
    try:
        if not isinstance(data, dict):
            raise Invalid("not an object")
        return data, digest(raw), validate(data.get("views"))
    except Invalid as err:
        raise store.Damaged(f"{store.FOLDER}/{NAME} is damaged. It was left as it is.") from err


def load(root: Path) -> dict:
    try:
        _, version, views = _stored(root)
    except store.Damaged:
        version, views = FRESH, defaults()
    return {"version": version, "views": views, "defaults": defaults()}


def save(root: Path, version, views) -> dict:
    checked = validate(views)
    with store.lock(root):
        data, now, _ = _stored(root)
        if version != now:
            raise Changed("The views were changed somewhere else. Nothing was written.")
        data = {**(data or {"schema": 1}), "views": checked}
        raw = store.save_file(root, NAME, data)
    return {"version": digest(raw), "views": checked}

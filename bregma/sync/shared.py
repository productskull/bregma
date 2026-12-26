"""The app's own JSON files from three versions: both changes, and this computer's where they meet."""

import datetime as dt

from .. import store
from ..tasks import views
from ..tasks.merge import HERE, three

FILES = ("order.json", "views.json", "days.json", store.SETTINGS)


class Unusable(Exception):
    """One of the versions is damaged."""


def _load(raw: bytes | None, kind: type):
    if raw is None:
        return None
    try:
        data = store.loads(raw)
    except ValueError as err:
        raise Unusable from err
    if not isinstance(data, kind):
        raise Unusable
    return data


def settings(base, here, there):
    if not all(isinstance(v, dict) for v in (here, there)):
        return there if three(base, here, there) not in (HERE, None) else here
    base = base if isinstance(base, dict) else {}
    out, gone = {}, object()
    for key in [*here, *(k for k in there if k not in here)]:
        b, h, t = (side.get(key, gone) for side in (base, here, there))
        if isinstance(h, dict) and isinstance(t, dict):
            value = settings(b, h, t)
        else:
            value = h if three(b, h, t) in (HERE, None) else t
        if value is not gone:
            out[key] = value
    return out


def order(base: list, here: list, there: list, renamed: dict[str, str]) -> list:
    """This computer's order with the other's new names after the ones they followed there."""
    side = three(base, here, there)
    here = [renamed.get(name, name) for name in here]
    if side and side != HERE:
        return there
    out = list(here)
    known = {*base, *here}
    if side is None:
        for i, name in enumerate(there):
            if name in known:
                continue
            before = next((n for n in reversed(there[:i]) if n in out), None)
            out.insert(out.index(before) + 1 if before is not None else 0, name)
    return out


def saved_views(base: dict | None, here: dict, there: dict) -> dict:
    def listed(data: dict | None) -> dict:
        found = views.defaults() if data is None else data.get("views")
        if not isinstance(found, list) or not all(isinstance(v, dict) and "id" in v for v in found):
            raise Unusable
        return {v["id"]: v for v in found}

    b, h, t = listed(base), listed(here), listed(there)
    lead, rest = (h, t) if list(h) != list(b) else (t, h)
    merged = []
    for key in [*lead, *(k for k in rest if k not in lead)]:
        old, mine, other = b.get(key), h.get(key), t.get(key)
        view = mine if three(old, mine, other) in (HERE, None) else other
        if view is None and None not in (old, other) and other != old:
            view = other  # removed here, changed there: it stays
        if view is not None:
            merged.append(view)
    plain = [{k: v for k, v in (d or {}).items() if k != "views"} for d in (base, here, there)]
    return {**settings(*plain), "views": merged[: views.LIMIT]}


def newer(here: bytes, there: bytes) -> bool:
    """For a brief: whether this computer's was made later. Two are never mixed."""
    times = [str((_load(raw, dict) or {}).get("at", "")) for raw in (here, there)]
    try:
        first, second = (dt.datetime.fromisoformat(t) for t in times)
        return first >= second
    except (ValueError, TypeError):
        return bool(times[0]) or not times[1]


def merge(name: str, base: bytes | None, here: bytes, there: bytes, renamed: dict[str, str]) -> bytes:
    """`name` is the file's name in `.bregma`."""
    if name == "order.json":
        made = order(*(_load(raw, list) or [] for raw in (base, here, there)), renamed)
    else:
        three_sides = [_load(raw, dict) for raw in (base, here, there)]
        made = (saved_views if name == "views.json" else settings)(*three_sides)
    return store.dumps(made)

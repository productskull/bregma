"""The list of Claude models, and what it says about one in use."""

import datetime as dt
import os

SOON = 30  # days before a model retires


def fetch() -> list[dict] | None:
    """What the API lists, or None when it cannot be asked now."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    try:
        return [_plain(one.model_dump(mode="json")) for one in anthropic.Anthropic(timeout=20).models.list()]
    except (anthropic.APIError, AttributeError, KeyError, TypeError):
        return None


def _plain(data: dict) -> dict:
    return {
        "id": data["id"],
        "name": data["display_name"],
        "line": data.get("line"),
        "released": str(data["created_at"])[:10],
        "retired": data.get("lifecycle") == "retired",
        "active": data.get("lifecycle", "active") == "active",
        "retires": str(data["retires_at"])[:10] if data.get("retires_at") else None,
    }


def _find(name: str, listed: list[dict]) -> dict | None:
    for one in listed:
        rest = one["id"].removeprefix(name + "-")
        if one["id"] == name or (rest != one["id"] and rest.isdecimal() and len(rest) == 8):
            return one
    return None


def judge(name: str, listed: list[dict], today: dt.date) -> dict:
    """{"label", "newer", "problem"} for a model in use."""
    out = {"label": name, "newer": None, "problem": None}
    if not listed:
        return out
    mine = _find(name, listed)
    if mine is None:
        return out | {"problem": f"The Claude API does not know {name}."}
    out["label"] = mine["name"]
    if mine["line"] and mine["released"] > "1971":
        later = [
            one
            for one in listed
            if one["line"] == mine["line"] and one["active"] and one["released"] > mine["released"]
        ]
        if later:
            out["newer"] = max(later, key=lambda one: one["released"])["name"]
    if mine["retired"]:
        out["problem"] = f"{mine['name']} is retired. Calls to it fail."
    elif mine["retires"] and dt.date.fromisoformat(mine["retires"]) <= today + dt.timedelta(days=SOON):
        day = dt.date.fromisoformat(mine["retires"])
        out["problem"] = f"{mine['name']} retires on {day:%d.%m.%Y}."
    return out

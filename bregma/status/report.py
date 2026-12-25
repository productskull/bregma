"""The report files: what they say, what of it needs a person, and the answer for the page."""

import datetime as dt
from pathlib import Path

from .. import __version__, store
from . import models
from .settings import NAME, Stop, machines
from .watch import FAILED, FINE, LATE, UNKNOWN

WORDS = {LATE: "did not run in time", FAILED: "failed", UNKNOWN: "cannot be judged"}
SIGN_IN_DAYS = 14
TOO_OLD = dt.timedelta(hours=26)


def file_name(machine: str) -> str:
    return f"status-{machine}.json"


def _problem(key: str, text: str, note: str = "", since: str | None = None, fix: str = "") -> dict:
    return {"key": key, "text": text, "note": note, "since": since, "fix": fix}


def problems(report: dict, today: dt.date) -> list[dict]:
    out = []
    for job in report["jobs"]:
        if job["state"] != FINE:
            text = f"{job['name']} {WORDS[job['state']]}"
            out.append(
                _problem(f"job {job['id']} {job['state']}", text, job["note"], job["since"], job["fix"])
            )
    for one in report["sign_ins"]:
        name, until = one["name"], one["until"] and dt.date.fromisoformat(one["until"])
        key = f"sign-in {name}"
        if one["ok"] is None:
            out.append(_problem(key, f"{name}: the sign-in cannot be checked", one["note"], one["since"]))
        elif not one["ok"] or (until and until < today):
            out.append(_problem(key, f"{name} is signed out", "", one["since"], one["fix"]))
        elif until and (until - today).days <= SIGN_IN_DAYS:
            text = f"{name}: the sign-in ends on {until:%d.%m.%Y}"
            out.append(_problem(f"{key} ends", text, "", None, one["fix"]))
    seen = set()
    for used in report["models"]["used"]:
        if used["model"] is None:
            text = f"{used['name']}: the model could not be found"
            out.append(_problem(f"model of {used['name']}", text))
            continue
        said = models.judge(used["model"], report["models"]["available"], today)["problem"]
        if said and said not in seen:
            seen.add(said)
            names = [u["name"] for u in report["models"]["used"] if u["model"] == used["model"]]
            out.append(_problem(f"model {used['model']}", said, f"Used by: {', '.join(names)}"))
    return out


def _text(value, empty: bool = True) -> str:
    if not isinstance(value, str) or (not empty and not value):
        raise ValueError
    return value


def _maybe(value) -> str | None:
    return None if value is None else _text(value)


def _time(value) -> str | None:
    if value is not None and dt.datetime.fromisoformat(value).tzinfo is None:
        raise ValueError
    return value


def _day(value) -> str | None:
    return None if value is None else dt.date.fromisoformat(value).isoformat()


def _flag(value) -> bool:
    if not isinstance(value, bool):
        raise ValueError
    return value


def _clean(data: dict) -> dict:
    """Exactly the known fields with their types. Raises for anything else."""
    if data["schema"] != 1:
        raise ValueError
    return {
        "written": _time(_text(data["written"])),
        "version": _text(data["app"]["version"]),
        "jobs": [
            {k: _text(j[k]) for k in ("id", "name", "note", "fix")}
            | {"state": j["state"] if j["state"] in (FINE, *WORDS) else UNKNOWN}
            | {k: _time(j[k]) for k in ("last_run", "since")}
            for j in data["jobs"]
        ],
        "sign_ins": [
            {k: _text(s[k]) for k in ("name", "note", "fix")}
            | {"ok": None if s["ok"] is None else _flag(s["ok"])}
            | {"until": _day(s["until"]), "since": _time(s["since"])}
            for s in data["sign_ins"]
        ],
        "models": {
            "checked": _day(data["models"]["checked"]),
            "available": [
                {k: _text(m[k], empty=False) for k in ("id", "name")}
                | {"line": _maybe(m["line"]), "released": _day(m["released"]), "retires": _day(m["retires"])}
                | {k: _flag(m[k]) for k in ("retired", "active")}
                for m in data["models"]["available"]
            ],
            "used": [
                {"name": _text(u["name"]), "job": _text(u["job"]), "model": _maybe(u["model"])}
                for u in data["models"]["used"]
            ],
        },
    }


def _machine(root: Path, name: str, now: dt.datetime) -> dict:
    empty = {"name": name, "written": None, "version": None, "jobs": [], "sign_ins": [], "newer": []}
    file = file_name(name)
    try:
        data, raw = store.load_file(root, file)
        if raw is None:
            return empty | {"problems": [_problem("silent", f"Nothing heard from {name} yet")]}
        report = _clean(data)
    except store.Damaged as err:
        return empty | {"problems": [_problem("damaged", str(err))]}
    except (KeyError, TypeError, ValueError, AttributeError):
        words = f"{store.FOLDER}/{file} cannot be read"
        return empty | {"problems": [_problem("damaged", words)]}
    listed, today = report["models"]["available"], now.date()
    found = problems(report, today)
    if now - dt.datetime.fromisoformat(report["written"]) > TOO_OLD:
        found.insert(0, _problem("silent", f"Nothing heard from {name}", since=report["written"]))
    newer: dict[str, dict] = {}
    labels = {}
    for used in report["models"]["used"]:
        if used["model"] is None:
            continue
        said = models.judge(used["model"], listed, today)
        labels.setdefault(used["job"], said["label"])
        if said["newer"]:
            row = newer.setdefault(
                used["model"], {"model": said["label"], "newer": said["newer"], "used_by": []}
            )
            row["used_by"].append(used["name"])
    return {
        "name": name,
        "written": report["written"],
        "version": report["version"],
        "jobs": [job | {"model": labels.get(job["id"])} for job in report["jobs"]],
        "sign_ins": report["sign_ins"],
        "newer": list(newer.values()),
        "problems": found,
    }


def overview(root: Path, now: dt.datetime) -> dict:
    """The answer of GET /status. `now` has a zone."""
    try:
        names, trouble = set(machines(root)), []
    except Stop as err:
        names, trouble = set(), [_problem("settings", str(err))]
    folder = root / store.FOLDER
    if folder.is_dir() and not folder.is_symlink():
        for path in folder.glob("status-*.json"):
            name = path.name.removeprefix("status-").removesuffix(".json")
            if NAME.fullmatch(name):
                names.add(name)
    found = [_machine(root, name, now) for name in sorted(names)]
    return {"version": __version__, "problems": trouble, "machines": found}

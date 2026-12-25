"""The `status` part of `.bregma/workspace.json` for one machine."""

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

from .. import store
from ..workspace import short_text
from .schedule import Schedule

NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
GRACE = 30
FAILED = r"\| (?:ERROR|CRITICAL) \|"
REPORT = ("08:15", "20:15")


class Stop(Exception):
    """The check cannot run. The words are for the person."""


@dataclass
class Job:
    id: str
    name: str
    wrong: str = ""  # why it cannot be judged
    when: Schedule | None = None
    grace: int = GRACE
    log: str = ""
    done: re.Pattern | None = None
    failed: re.Pattern | None = None
    file: str = ""
    command: list[str] = field(default_factory=list)
    fix: str = ""


@dataclass
class SignIn:
    name: str
    command: list[str]
    ok: str
    until: str
    fix: str = ""


@dataclass
class ModelUse:
    name: str
    file: str
    find: re.Pattern
    job: str = ""


@dataclass
class Machine:
    name: str
    jobs: list[Job]
    sign_ins: list[SignIn]
    models: list[ModelUse]
    report: list[dt.time]
    alert: list[str]


def _command(value) -> list[str] | None:
    if not isinstance(value, list) or not all(isinstance(v, str) and "\0" not in v for v in value):
        return None
    return value if value and value[0] else None


def _pattern(value) -> re.Pattern | None:
    try:
        return re.compile(value) if isinstance(value, str) and 0 < len(value) <= 500 else None
    except re.error:
        return None


def _job(given, seen: set[str]) -> Job:
    if not isinstance(given, dict) or not isinstance(given.get("id"), str) or not NAME.fullmatch(given["id"]):
        raise Stop("Each job in status needs an id of small letters, digits and dashes.")
    if given["id"] in seen:
        raise Stop(f"Two jobs in status have the id {given['id']}.")
    seen.add(given["id"])
    job = Job(given["id"], short_text(given.get("name"), 80) or given["id"])
    job.fix = short_text(given.get("fix"), 500) or ""
    if "command" in given:
        job.command = _command(given["command"]) or []
        job.wrong = "" if job.command else "command is not a list of words."
        return job
    try:
        job.when = Schedule.parse(given.get("when") or "")
    except (ValueError, AttributeError):
        job.wrong = "when is not a cron line of five fields."
        return job
    job.grace = given.get("grace", GRACE)
    if type(job.grace) is not int or not 0 <= job.grace <= 1440:
        job.wrong = "grace is not a number of minutes up to 1440."
        return job
    job.file, job.log = (short_text(given.get(key), 500) or "" for key in ("file", "log"))
    if job.file:
        return job
    job.done, job.failed = _pattern(given.get("done")), _pattern(given.get("failed", FAILED))
    if not job.log:
        job.wrong = "It needs a log, a file or a command."
    elif not job.done or not job.failed:
        job.wrong = "done or failed is not a pattern."
    return job


def _times(value) -> list[dt.time]:
    try:
        return sorted(dt.datetime.strptime(v, "%H:%M").time() for v in value)
    except (TypeError, ValueError):
        raise Stop('status report must be a list of times like "08:15".') from None


def _list(data: dict, key: str) -> list:
    value = data.get(key, [])
    if not isinstance(value, list):
        raise Stop(f"status {key} is not a list.")
    return value


def machines(root: Path) -> dict:
    """The settings of every machine, unchecked. Raises Stop when the settings are damaged."""
    data, damaged = store.read_settings(root)
    if damaged:
        raise Stop(damaged)
    status = data.get("status")
    found = status.get("machines") if isinstance(status, dict) else None
    if not isinstance(found, dict):
        return {}
    return {k: v for k, v in found.items() if NAME.fullmatch(k) and isinstance(v, dict)}


def load(root: Path, name: str) -> Machine:
    given = machines(root).get(name)
    if given is None:
        raise Stop(f"There is no machine {name} under status in {store.NAMED}.")
    seen: set[str] = set()
    jobs = [_job(one, seen) for one in _list(given, "jobs")]
    sign_ins, models = [], []
    for one in _list(given, "sign_ins"):
        one = one if isinstance(one, dict) else {}
        label, command = short_text(one.get("name"), 80), _command(one.get("command"))
        ok, until = short_text(one.get("ok"), 80), short_text(one.get("until"), 80)
        if not (label and command and ok):
            raise Stop("Each sign-in in status needs a name, a command and ok.")
        sign_ins.append(SignIn(label, command, ok, until or "", short_text(one.get("fix"), 500) or ""))
    for one in _list(given, "models"):
        one = one if isinstance(one, dict) else {}
        label, file, find = (
            short_text(one.get("name"), 80),
            short_text(one.get("in"), 500),
            _pattern(one.get("find")),
        )
        if not (label and file and find and find.groups == 1):
            raise Stop("Each model in status needs a name, in, and find with one group.")
        models.append(ModelUse(label, file, find, short_text(one.get("job"), 40) or ""))
    alert = _command(given["alert"]) if "alert" in given else []
    if alert is None:
        raise Stop("status alert is not a list of words.")
    return Machine(name, jobs, sign_ins, models, _times(given.get("report", REPORT)), alert)

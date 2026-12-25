"""One check of one machine: look, compare with the last time, write and tell only when it matters."""

import datetime as dt
import json
from pathlib import Path

from .. import __version__, store
from . import models, watch
from .report import file_name, problems
from .settings import Machine

REMIND = dt.timedelta(hours=24)


def _read(state: Path, name: str) -> dict:
    """What was remembered. A damaged memory is only forgotten, never a reason to stop."""
    try:
        data = store.loads((state / name).read_bytes())
    except (OSError, ValueError):
        data = None
    return data if isinstance(data, dict) else {}


class Memory:
    """What this machine keeps between checks, outside the workspace."""

    def __init__(self, root: Path, machine: str):
        self.state, self.name = store.state_dir(root), f"status-{machine}.json"
        data = _read(self.state, self.name)

        def part(key: str) -> dict:
            return data[key] if isinstance(data.get(key), dict) else {}

        self.since, self.once = part("since"), part("once")
        self.models, self.alert, self.written = part("models"), part("alert"), part("written")

    def save(self) -> None:
        keys = ("since", "once", "models", "alert", "written")
        with store.open_dir(self.state.resolve()) as fd:
            store.write_atomic(fd, self.name, store.dumps({k: getattr(self, k) for k in keys}))


def _confirmed(memory: Memory, key: str, bad: bool, now: str) -> bool:
    """Whether a failing command counts: it has to fail in two checks in a row."""
    if not bad:
        memory.once.pop(key, None)
        return False
    first = memory.once.setdefault(key, now) != now
    return first


def _since(memory: Memory, key: str, bad: bool, now: str) -> str | None:
    if not bad:
        memory.since.pop(key, None)
        return None
    return memory.since.setdefault(key, now)


def _look(root: Path, machine: Machine, memory: Memory, now: dt.datetime) -> dict:
    stamp = now.astimezone().isoformat(timespec="seconds")
    jobs, sign_ins = [], []
    for job in machine.jobs:
        seen, key = watch.look(root, job, now), f"job {job.id}"
        bad = seen["state"] != watch.FINE
        if job.command and not job.wrong:
            confirmed = _confirmed(memory, key, bad, stamp)
            if bad and not confirmed:
                seen |= {"state": watch.FINE, "note": ""}
                bad = False
        jobs.append(seen | {"since": _since(memory, key, bad, seen["since"] or stamp)})
    for one in machine.sign_ins:
        seen, key = watch.sign_in(root, one), f"sign-in {one.name}"
        bad = seen["ok"] is not True
        confirmed = _confirmed(memory, key, bad, stamp)
        if bad and not confirmed:
            seen, bad = seen | {"ok": True, "note": ""}, False
        sign_ins.append(seen | {"since": _since(memory, key, bad, stamp)})
    if machine.models and memory.models.get("checked") != now.date().isoformat():
        listed = models.fetch()
        if listed is not None:
            memory.models = {"checked": now.date().isoformat(), "available": listed}
    return {
        "schema": 1,
        "machine": machine.name,
        "written": stamp,
        "app": {"version": __version__},
        "jobs": jobs,
        "sign_ins": sign_ins,
        "models": {
            "checked": memory.models.get("checked"),
            "available": memory.models.get("available", []),
            "used": [watch.model(root, use) for use in machine.models],
        },
    }


def _signature(report: dict, today: dt.date) -> str:
    """What makes a new report worth writing. Times of runs do not."""
    used, listed = report["models"]["used"], report["models"]["available"]
    return json.dumps(
        [
            [[j["id"], j["name"], j["state"], j["fix"]] for j in report["jobs"]],
            [[s["name"], s["ok"], s["until"]] for s in report["sign_ins"]],
            [[u, models.judge(u["model"], listed, today) if u["model"] else None] for u in used],
            report["app"],
        ]
    )


def _is_time(machine: Machine, last: str | None, now: dt.datetime) -> bool:
    """Whether one of the fixed times has passed since the last report."""
    try:
        written = dt.datetime.fromisoformat(last).astimezone().replace(tzinfo=None)
    except (TypeError, ValueError):
        return True
    days = (now.date(), now.date() - dt.timedelta(days=1))
    times = [dt.datetime.combine(day, time) for day in days for time in machine.report]
    return any(written < at <= now for at in times)


def _tell(root: Path, machine: Machine, memory: Memory, found: list[dict], now: dt.datetime) -> str:
    """Runs the alert command when there is a reason. Returns what went wrong with it."""
    keys = sorted(one["key"] for one in found)
    before = memory.alert.get("keys", [])
    try:
        again = now - dt.datetime.fromisoformat(memory.alert["at"]) >= REMIND
    except (KeyError, TypeError, ValueError):
        again = True
    if keys == before and not (keys and again):
        return ""
    lines = [f"All fine again: {machine.name}"]
    if found:
        lines = [f"{'1 thing' if len(found) == 1 else f'{len(found)} things'} to look at: {machine.name}"]
        for one in found:
            since = one["since"] and f", since {dt.datetime.fromisoformat(one['since']):%d.%m. %H:%M}"
            lines.append(f"- {one['text']}{since or ''}{'. ' + one['note'] if one['note'] else ''}")
            if one["fix"]:
                lines.append(f"  {one['fix']}")
    code, out = watch.call(machine.alert, root, ("\n".join(lines) + "\n").encode())
    if code != 0:
        return f"The alert could not be sent: {watch.cut(out)}"
    memory.alert = {"keys": keys, "at": now.isoformat(timespec="seconds")}
    return ""


def check(root: Path, machine: Machine, now: dt.datetime) -> tuple[list[dict], bool, str]:
    """(problems, whether the report was written, what went wrong with the alert)"""
    memory = Memory(root, machine.name)
    report = _look(root, machine, memory, now)
    name = file_name(machine.name)
    signature = _signature(report, now.date())
    write = (
        signature != memory.written.get("signature")
        or _is_time(machine, memory.written.get("at"), now)
        or not (root / store.FOLDER / name).exists()
    )
    if write:
        with store.lock(root):
            store.save_file(root, name, report)
        memory.written = {"signature": signature, "at": report["written"]}
    found = problems(report, now.date())
    trouble = _tell(root, machine, memory, found, now) if machine.alert else ""
    memory.save()
    return found, write, trouble

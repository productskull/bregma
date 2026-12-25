"""Looking at one job, sign-in or model. Never raises for what it finds; it says Unknown."""

import datetime as dt
import json
import os
import re
import signal
import subprocess
from pathlib import Path

from .settings import Job, ModelUse, SignIn

FINE, LATE, FAILED, UNKNOWN = "fine", "late", "failed", "unknown"
TIME = re.compile(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d(?::\d\d)?)")
SECONDS = 30
MAX_LOG = 32 * 1024 * 1024
MAX_LINE = 200


def cut(text: str) -> str:
    """One line of outside text, without control characters."""
    return "".join(c if c.isprintable() else " " for c in text).strip()[:MAX_LINE]


def inside(root: Path, given: str) -> Path | None:
    try:
        path = (root / given).resolve()
        return path if path.is_relative_to(root) else None
    except (OSError, ValueError, RuntimeError):
        return None


def call(command: list[str], root: Path, data: bytes = b"") -> tuple[int | None, str]:
    """(exit code, output). The code is None when it could not run or did not end."""
    words = [os.path.expanduser(word) if word.startswith("~/") else word for word in command]
    try:
        process = subprocess.Popen(
            words,
            cwd=root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except OSError as err:
        return None, f"{words[0]} could not be started: {err.strerror}"
    try:
        out, _ = process.communicate(data, timeout=SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return None, f"{words[0]} did not end within {SECONDS} seconds."
    return process.returncode, out[: 1024 * 1024].decode("utf-8", "replace")


def _first(text: str) -> str:
    return cut(next((line for line in text.splitlines() if line.strip()), ""))


def _due(job: Job, now: dt.datetime) -> dt.datetime | None:
    """The last time it was due and has had its time to finish."""
    return job.when.last(now - dt.timedelta(minutes=job.grace))


def _lines(path: Path):
    """The lines of a log with their time, the rotated one before it first."""
    for part in (path.with_name(path.name + ".1"), path):
        if not part.is_file():
            continue
        with part.open("rb") as f:
            f.seek(max(0, part.stat().st_size - MAX_LOG))
            for raw in f:
                line = raw.decode("utf-8", "replace")
                if match := TIME.search(line):
                    try:
                        yield dt.datetime.fromisoformat(f"{match[1]}T{match[2]}"), line
                    except ValueError:
                        continue


def _log(job: Job, path: Path, now: dt.datetime) -> tuple[str, dt.datetime | None, str, dt.datetime | None]:
    done = failed = None
    words = ""
    for at, line in _lines(path):
        if at > now + dt.timedelta(minutes=5):
            continue
        if job.done.search(line):
            done, failed = at, None
        elif job.failed.search(line):
            failed, words = at, line
    if failed:
        return FAILED, done, cut(words), failed
    due = _due(job, now)
    if due and (done is None or done < due):
        return LATE, done, "", due
    return FINE, done, "", None


def look(root: Path, job: Job, now: dt.datetime) -> dict:
    """What a report says about a job. `since` is None when only the check can know it."""

    def stamp(at: dt.datetime | None) -> str | None:
        return at.astimezone().isoformat(timespec="seconds") if at else None

    def answer(state: str, last=None, note: str = "", began=None) -> dict:
        return {
            "id": job.id,
            "name": job.name,
            "state": state,
            "last_run": stamp(last),
            "note": note,
            "fix": job.fix,
            "since": stamp(began),
        }

    if job.wrong:
        return answer(UNKNOWN, note=job.wrong)
    if job.command:
        code, out = call(job.command, root)
        return answer(FINE if code == 0 else FAILED, now, _first(out))
    given = job.file or job.log
    path = inside(root, given)
    if path is None:
        return answer(UNKNOWN, note=f"{given} leads outside the workspace.")
    try:
        if not path.is_file():
            return answer(UNKNOWN, note=f"{given} is not there.")
        if job.log:
            return answer(*_log(job, path, now))
        last = dt.datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return answer(UNKNOWN, note=f"{given} cannot be read.")
    due = _due(job, now)
    if due and last < due:
        return answer(LATE, last, began=due)
    return answer(FINE, last)


def sign_in(root: Path, one: SignIn) -> dict:
    """{"name", "ok", "until", "note", "fix"}. `ok` is None when it cannot be told."""
    code, out = call(one.command, root)
    try:
        data = json.loads(out)
        ok = data[one.ok]
        if not isinstance(ok, bool):
            raise ValueError
    except (ValueError, KeyError, TypeError, RecursionError):
        note = _first(out) if code is None else "The answer could not be read."
        return {"name": one.name, "ok": None, "until": None, "note": note, "fix": one.fix}
    until = None
    try:
        at = dt.datetime.fromisoformat(data[one.until])
        until = (at.astimezone() if at.tzinfo else at).date().isoformat()
    except (ValueError, KeyError, TypeError):
        pass
    return {"name": one.name, "ok": ok, "until": until, "note": "", "fix": one.fix}


def model(root: Path, use: ModelUse) -> dict:
    """{"name", "job", "model"}. `model` is None when it was not found."""
    path, found = inside(root, use.file), None
    try:
        if path and path.stat().st_size <= 4 * 1024 * 1024:
            match = use.find.search(path.read_text("utf-8", "replace"))
            found = cut(match[1]) if match and match[1] else None
    except OSError:
        pass
    return {"name": use.name, "job": use.job, "model": found}

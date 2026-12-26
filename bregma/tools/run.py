"""Allowing and running a tool, and what it said last.

A tool is code the person or their agent wrote. It runs as the person, like any program they start,
so nothing here pretends to lock it in. What is made sure: it runs only after a yes for exactly these
files, what it is given is data and never part of a command, and it ends.
"""

import contextlib
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .. import store
from ..chat import Wrong, from_json
from . import NotAllowed, ToolError
from .describe import DATA, Tool, files, get, mark, values

ALLOWED = "tools.json"  # on this computer only, so that a tool that came in by sync needs a yes here
MAX_OUT = 1024 * 1024
MAX_SAID = 2000
ENV = ("HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "SSH_AUTH_SOCK")


def _allowed(root: Path) -> dict:
    try:
        data = json.loads((store.state_dir(root) / ALLOWED).read_bytes())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def state(root: Path, tool: Tool) -> str:
    """broken, skill (nothing to run), new, changed or ready."""
    if tool.problem:
        return "broken"
    if not tool.run and not tool.page:
        return "skill"
    was = _allowed(root).get(tool.id)
    return "new" if was is None else "ready" if was == mark(tool) else "changed"


def allow(root: Path, tool: Tool, seen: str) -> None:
    """`seen` is the mark of what the person looked at."""
    if tool.problem or not (tool.run or tool.page):
        raise ToolError(tool.problem or "This tool has nothing to run.")
    if mark(tool) != seen:
        raise NotAllowed("The tool was changed meanwhile. Look at it again.")
    with store.lock(root):
        data = _allowed(root) | {tool.id: seen}
        with store.open_dir(store.state_dir(root)) as fd:
            store.write_atomic(fd, ALLOWED, store.dumps(data))


# The last result --------------------------------------------------------------------------------


def _place(tool: Tool) -> str:
    return f"tool-{tool.id}.json"


def last(root: Path, tool: Tool) -> dict | None:
    """What it said last, or None. A damaged file counts as none."""
    try:
        data, _ = store.load_file(root, _place(tool))
        if not isinstance(data, dict) or not isinstance(data.get("ok"), bool):
            return None
        if data.get("card") is not None:
            from_json(data["card"])
        text = all(isinstance(data.get(key, ""), str) for key in ("at", "why"))
        return {"at": "", "why": "", "card": None, **data} if text else None
    except (store.Damaged, Wrong):
        return None


def keep(root: Path, tool: Tool, card: dict | None, why: str = "") -> dict:
    """A run that failed keeps the last good card beside its reason."""
    if card is None:
        before = last(root, tool)
        card = before["card"] if before else None
    done = {
        "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ok": not why, "why": why, "card": card,
    }  # fmt: skip
    with store.lock(root):
        store.save_file(root, _place(tool), done)
    return done


# Running ----------------------------------------------------------------------------------------


def _environment(root: Path, tool: Tool) -> dict[str, str]:
    env = {key: os.environ[key] for key in ENV if key in os.environ}
    # the folder of this Bregma first, so that `bregma` and `python3` are always there
    own = str(Path(sys.executable).parent)
    env["PATH"] = os.pathsep.join([own, os.environ.get("PATH", "/usr/bin:/bin")])
    env |= {"BREGMA_WORKSPACE": str(root), "BREGMA_TOOL_DATA": str(tool.folder / DATA)}
    if home := os.environ.get("BREGMA_STATE_DIR"):
        env["BREGMA_STATE_DIR"] = home
    return env


def _end(process: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def start(root: Path, tool: Tool, given: dict, unchecked: bool = False) -> dict:
    """Runs it to the end and returns its card. Raises ToolError with what the tool said."""
    if tool.problem:
        raise ToolError(tool.problem)
    if not tool.run:
        raise ToolError("This tool has nothing to run. Its skill fills it with bregma tool show.")
    inputs = values(tool, given)
    if not unchecked and state(root, tool) != "ready":
        raise NotAllowed(f"{tool.name} is new or was changed. Look at it and allow it first.")
    (tool.folder / DATA).mkdir(exist_ok=True)
    told = json.dumps({"inputs": inputs, "today": dt.date.today().isoformat()}, ensure_ascii=False)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as said:
        try:
            process = subprocess.Popen(
                tool.run, cwd=tool.folder, env=_environment(root, tool), stdin=subprocess.PIPE,
                stdout=out, stderr=said, start_new_session=True,
            )  # fmt: skip
        except (OSError, ValueError) as err:
            raise ToolError(f"{tool.run[0][:80]} could not be started: {err}") from None
        until = time.monotonic() + tool.seconds
        try:
            with contextlib.suppress(BrokenPipeError):  # it does not have to read its inputs
                process.stdin.write(told.encode())
                process.stdin.close()
            while process.poll() is None:
                if time.monotonic() > until:
                    raise ToolError(f"It took longer than {tool.seconds} seconds and was ended.")
                if os.fstat(out.fileno()).st_size > MAX_OUT or os.fstat(said.fileno()).st_size > 20 * MAX_OUT:
                    raise ToolError("It printed too much and was ended.")
                time.sleep(0.02)
        finally:
            _end(process)  # and whatever it left running
        said.seek(max(0, said.seek(0, os.SEEK_END) - MAX_SAID))
        words = "".join(
            c if c.isprintable() or c == "\n" else " " for c in said.read().decode("utf-8", "replace")
        )
        if process.returncode:
            raise ToolError(f"It ended with an error ({process.returncode}). {words.strip()}".strip())
        out.seek(0)
        return card(out.read(MAX_OUT + 1))


def card(raw: bytes) -> dict:
    """A card as JSON, checked."""
    if len(raw) > MAX_OUT:
        raise ToolError("The card is too large.")
    try:
        data = store.loads(raw)
        from_json(data)
    except Wrong as err:
        raise ToolError(f"The card cannot be used: {err}") from None
    except ValueError as err:
        hint = " A tool prints one card as JSON and nothing else; everything else goes to standard error."
        raise ToolError(f"That is no card: {err}.{hint}") from None
    return data


# For the page -----------------------------------------------------------------------------------


def running(root: Path, tool_id: str) -> bool:
    fd = lock(root, tool_id)
    if fd is None:
        return True
    os.close(fd)
    return False


def lock(root: Path, tool_id: str) -> int | None:
    """One run of a tool at a time. None while another one goes on."""
    import fcntl

    if not re.fullmatch(r"[a-z0-9-]{1,40}", tool_id):
        raise ToolError("That is no tool.")
    path = store.state_dir(root) / f"tool-{tool_id}.lock"
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        os.close(fd)
        return None


def about(root: Path, tool: Tool) -> dict:
    """A tool as the page shows it."""
    try:
        how, seen, names = state(root, tool), "" if tool.problem else mark(tool), []
        if how in ("new", "changed"):
            names = list(files(tool))
    except (ToolError, OSError) as err:
        tool.problem = str(err)
        how, seen, names = "broken", "", []
    return {
        "id": tool.id, "name": tool.name, "about": tool.about, "home": tool.home, "state": how,
        "page": bool(tool.page),
        "problem": tool.problem, "run": tool.run, "files": names, "mark": seen,
        "folder": tool.folder.relative_to(root).as_posix(),
        "inputs": [vars(one) for one in tool.inputs],
        "running": running(root, tool.id), "last": last(root, tool),
    }  # fmt: skip


__all__ = ["about", "allow", "card", "get", "keep", "last", "lock", "running", "start", "state"]

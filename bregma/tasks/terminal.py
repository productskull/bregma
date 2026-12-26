"""What the commands for tasks share: finding the workspace, answers as text or JSON, exit codes."""

import json
import os
import sys
from pathlib import Path

from .. import store as disk
from .. import workspace
from . import show
from .errors import Changed, TaskError
from .store import TaskStore

FAILED, USAGE, CHANGED = 1, 2, 4  # 0 is fine


class Stop(Exception):
    def __init__(self, message: str, code: int = USAGE):
        super().__init__(message)
        self.code = code


def safely(command):
    def func(args) -> int:
        try:
            return command(args)
        except Stop as err:
            code, words, task = err.code, str(err), None
        except TaskError as err:
            code, words, task = code_of(err), str(err), getattr(err, "task", None)
        except (disk.Damaged, OSError, UnicodeDecodeError) as err:
            code, words, task = FAILED, str(err), None
        if args.json:
            print_json({"error": words, "code": code, "task": task.json(full=True) if task else None})
        else:
            print(f"bregma: {show.plain(words)}", file=sys.stderr)
            if task:
                print(show.full(task))
        return code

    return func


def writes(command):
    """For a command that changes tasks: the streak sees the change."""

    def func(args) -> int:
        from ..streak.hook import counted  # here, because it reads tasks itself

        with counted(folder(args.folder)):
            return command(args)

    return safely(func)


def code_of(err: TaskError) -> int:
    return CHANGED if isinstance(err, Changed) else FAILED


def print_json(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def folder(given: str | None) -> Path:
    """The workspace: named, else the one a tool runs for, else the one around the current folder, else
    the last one opened."""
    given = given or os.environ.get("BREGMA_WORKSPACE")
    if given is not None:
        path = Path(given).expanduser()
        if not path.is_dir():
            raise Stop(f"{path} is not a folder.")
        return path.resolve()
    here = Path.cwd()
    for path in (here, *here.parents):
        if (path / disk.NAMED).is_file():
            return path
    last = disk.last_workspace()
    if last is None or not last.is_dir():
        raise Stop("No workspace folder. Give one with --folder.")
    return last.resolve()


def open_store(args) -> TaskStore:
    root = folder(args.folder)
    return TaskStore(root, workspace.load(root))


def texts(*given: str) -> list[str]:
    if given.count("-") > 1:
        raise Stop("Only one text can come from standard input.")
    return [sys.stdin.read() if text == "-" else text for text in given]


def each(args, names: list[str], work, words) -> int:
    """`work(given)` for each task on its own: one that fails does not stop the others."""
    rows, code = [], 0
    for given in dict.fromkeys(names):
        try:
            out = work(given)
            rows.append({"name": out["task"].name, "ok": True, **_plain(out)})
            if not args.json:
                print(words(out))
        except (TaskError, OSError) as err:
            mine = code_of(err) if isinstance(err, TaskError) else FAILED
            code = max(code, mine)
            now = getattr(err, "task", None)
            rows.append({"name": given, "ok": False, "error": str(err), "code": mine})
            if now:
                rows[-1]["task"] = now.json(full=True)
            if not args.json:
                print(f"bregma: {show.plain(f'{given}: {err}')}", file=sys.stderr)
                if now:
                    print(show.full(now))
    if args.json:
        print_json({"results": rows})
    return code


def _plain(out: dict) -> dict:
    return {k: v.json(full=True) if k == "task" else v for k, v in out.items()}

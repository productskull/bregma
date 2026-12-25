"""Builds the UI in a source checkout when the built files are missing or older than `ui/`.

A packaged install has no `ui/` next to the package and needs no Node. `BREGMA_SKIP_BUILD=1`
turns the check off.
"""

import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
Runner = Callable[[list[str], Path], tuple[int, str]]


class BuildError(Exception):
    """The words are for the person."""


def _run(command: list[str], cwd: Path) -> tuple[int, str]:
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, errors="replace")
    return done.returncode, done.stdout + done.stderr


def _newest(folder: Path) -> float:
    """The latest change under `folder`, a removed file included (its folder changes)."""
    newest = 0.0
    for here, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "node_modules"]
        newest = max(newest, os.stat(here).st_mtime)
        for name in files:
            if name == ".DS_Store" or name.endswith(".tsbuildinfo"):
                continue
            try:
                newest = max(newest, os.stat(os.path.join(here, name)).st_mtime)
            except OSError:
                continue
    return newest


def needed(package: Path = PACKAGE) -> bool:
    ui = package.parent / "ui"
    if not (ui / "package.json").is_file():
        return False
    built = package / "web" / "index.html"
    return not built.is_file() or built.stat().st_mtime < _newest(ui)


def _install_needed(ui: Path) -> bool:
    modules = ui / "node_modules"
    if not modules.is_dir():
        return True
    lock = ui / "package-lock.json"
    done = modules / ".package-lock.json"  # npm writes it at the end of an install
    stamp = done if done.is_file() else modules
    return lock.is_file() and lock.stat().st_mtime > stamp.stat().st_mtime


def ensure(package: Path = PACKAGE, run: Runner = _run, find=shutil.which, say=print) -> bool:
    """Build if needed. True when it built."""
    if os.environ.get("BREGMA_SKIP_BUILD") == "1" or not needed(package):
        return False
    npm = find("npm")
    if not npm or not find("node"):
        raise BuildError("Node is needed to build the interface. Install Node 22 or newer and try again.")
    ui = package.parent / "ui"
    steps = [[npm, "run", "build"]]
    if _install_needed(ui):
        steps.insert(0, [npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"])
    say("Building the interface, this takes a moment...", flush=True)
    for command in steps:
        code, output = run(command, ui)
        if code != 0:
            raise BuildError(f"{output.rstrip()}\nThe interface could not be built.")
    return True

"""`bregma update`: the newest version of the app, then the skills and templates of the workspace."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .. import __version__, build, versions
from ..setup import plan as plans
from ..tasks.terminal import Stop, folder
from . import installed, pypi

NEWER = 10
VERSION = "from importlib.metadata import version; print(version('bregma'))"


def add_parser(commands) -> None:
    words = "bring Bregma up to date, then the skills and templates of the workspace"
    sub = commands.add_parser("update", help=words, description=words)
    sub.add_argument("folder", nargs="?", help="the workspace; default: the one you are in, or the last one")
    sub.add_argument(
        "--check", action="store_true", help=f"only look; the exit code is {NEWER} for a newer version"
    )
    sub.set_defaults(func=run)


def _say(words: str) -> None:
    print(words, flush=True)  # before the output of the programs started below


def _sorry(words: str) -> None:
    print(f"bregma: {words}", file=sys.stderr, flush=True)


def _look() -> bool:
    """Says what PyPI has. True when that is newer. Raises NoAnswer."""
    newest = pypi.newest()
    if versions.newer(newest, __version__):
        _say(f"Bregma {__version__} is installed, {newest} is out.\nWhat is new: {pypi.NOTES}")
        return True
    if newest == __version__:
        _say(f"Bregma {__version__} is up to date.")
    else:
        _say(f"Bregma {__version__} is newer than {newest}, the newest release.")
    return False


def _version_now() -> str:
    """The version on disk. The running process is still the old one, so a new one is asked."""
    done = subprocess.run([sys.executable, "-I", "-c", VERSION], capture_output=True, text=True)
    return done.stdout.strip()


def _upgrade(how: installed.Installed) -> bool:
    """Lets uv install the newest version. True when the version changed."""
    uv = shutil.which("uv")
    if uv is None:
        _sorry(f"uv was not found. Run it yourself: {how.command}")
        return False
    where = os.environ | {"UV_TOOL_DIR": str(how.prefix.parent)}
    if subprocess.run([uv, "tool", "upgrade", "bregma"], env=where).returncode != 0:
        _sorry("uv could not install it. Its words are above.")
        return False
    now = _version_now()
    if not versions.newer(now, __version__):
        _sorry(
            f"It is still {__version__}, because it was installed with a fixed version or from a file."
            f" This installs the newest one: {how.command}"
        )
        return False
    _say(f"Bregma is now {now}.")
    return True


def _workspace(given: str | None) -> Path | None:
    """The workspace. Only a folder that was named and is not there is an error."""
    try:
        return folder(given)
    except Stop:
        if given is not None:
            raise
        return None


def _renew(root: Path | None) -> int:
    """The part of the workspace, done by the version that is on disk now."""
    if root is None or plans.saved(root) is None:
        return 0  # no workspace that setup made, so there is nothing of it to renew
    return subprocess.run([sys.executable, "-I", "-m", "bregma", "setup", str(root), "--update"]).returncode


def run(args) -> int:
    try:
        return _run(args)
    except Stop as err:
        _sorry(str(err))
        return 2
    except EOFError:
        _sorry("no answer. Nothing was changed.")
        return 1


def _run(args) -> int:
    root = _workspace(args.folder)
    how = installed.look()
    if not args.check and how.kind != installed.TOOL:
        if how.kind == installed.CHECKOUT:
            _sorry(f"This Bregma runs from its source in {build.PACKAGE.parent}. Update it there with git.")
        else:
            _sorry("This Bregma was not installed with uv tool. Update it the way it was installed.")
        return 1
    try:
        newer = _look()
    except pypi.NoAnswer as err:
        _sorry(str(err))
        return 1 if args.check else (_renew(root) or 1)
    if args.check:
        return NEWER if newer else 0
    changed = False
    if newer:
        if input("Install it? [y/N]: ").strip().lower() not in ("y", "yes"):
            _say("Nothing was changed.")
            return 0
        changed = _upgrade(how)
    code = _renew(root)
    if changed:
        _say("\nIf Bregma is running, stop it with Ctrl-C and run bregma open again.")
    return code or int(newer and not changed)

"""What this computer already knows about the person. Only read, only offered as a default, never sent."""

import contextlib
import os
import pwd
import re
import shutil
import subprocess
import sys

from .. import workspace

SECONDS = 5


def _said(*command: str) -> str:
    """What a program of the system answers, or nothing."""
    path = shutil.which(command[0])
    if path is None:
        return ""
    with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
        done = subprocess.run(
            [path, *command[1:]], stdin=subprocess.DEVNULL, capture_output=True, timeout=SECONDS, text=True
        )
        if done.returncode == 0:
            return done.stdout.strip()
    return ""


def person() -> str:
    """The full name of the account, otherwise the name git uses."""
    account = ""
    with contextlib.suppress(KeyError, UnicodeError):
        account = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0]
    for name in (account, _said("git", "config", "--global", "user.name")):
        if usable := workspace.short_text(name, 80):
            return usable
    return ""


def language(known) -> str:
    """The first language the person prefers that setup has, otherwise English."""
    wanted = _said("defaults", "read", "-g", "AppleLanguages") if sys.platform == "darwin" else ""
    wanted = wanted or os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    for code in re.findall(r"\b([a-z]{2})(?=[-_]|\b)", wanted):
        if code in known:
            return code
    return "en"


def time_zone() -> str:
    """Like Europe/Berlin."""
    with contextlib.suppress(OSError):
        _, found, name = os.path.realpath("/etc/localtime").partition("zoneinfo/")
        if found and re.fullmatch(r"[A-Za-z0-9_+/-]{1,60}", name):
            return name
    return ""

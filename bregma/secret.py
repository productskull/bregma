"""Getting a password or token when a command needs it: from the environment or a password manager.

It never stands in the settings, because those travel with the workspace. Only commands in a
terminal ask for one, never the server.
"""

import os
import signal
import subprocess
from pathlib import Path

SECONDS = 30


class NoSecret(Exception):
    """The words are for the person and hold nothing of the secret."""


def _asked(name: str, command: list[str], root: Path) -> str:
    """The first line a password manager prints. What it says on the side is not repeated."""
    words = [os.path.expanduser(word) if word.startswith("~/") else word for word in command]
    try:
        process = subprocess.Popen(
            words,
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as err:
        raise NoSecret(f"{name}_command could not be started: {err.strerror}.") from None
    try:
        out, _ = process.communicate(timeout=SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise NoSecret(f"{name}_command did not end within {SECONDS} seconds.") from None
    if process.returncode:
        raise NoSecret(f"{name}_command failed with exit code {process.returncode}.")
    return out.decode("utf-8", "replace").split("\n")[0].rstrip("\r")


def get(name: str, env: str, command: list[str], root: Path) -> str:
    """`name` is what the settings call it: `<name>_env` or `<name>_command`."""
    if env:
        found = os.environ.get(env, "")
        if not found:
            raise NoSecret(f"The variable {env} is empty or not set.")
    else:
        found = _asked(name, command, root)
        if not found:
            raise NoSecret(f"{name}_command printed nothing.")
    if not found.isprintable():
        raise NoSecret(f"The {name} holds characters that cannot be sent.")
    return found

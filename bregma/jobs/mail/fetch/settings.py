"""The `mail.fetch` part of `.bregma/workspace.json`, and getting a password when it is needed."""

import os
import re
import signal
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .. import Stop

NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
THIS_COMPUTER = ("127.0.0.1", "::1", "localhost")
SECURITY = ("tls", "starttls", "none")
SECONDS = 30


class Problem(Exception):
    """One mailbox cannot be fetched now. The others go on."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass
class Imap:
    id: str
    host: str
    user: str
    port: int
    security: str = "tls"
    folders: list[str] = field(default_factory=lambda: ["INBOX"])
    password_env: str = ""
    password_command: list[str] = field(default_factory=list)

    @property
    def place(self) -> str:
        """What the memory belongs to. Another mailbox under the same id starts anew."""
        return f"{self.user}@{self.host}:{self.port}"


@dataclass
class Folder:
    id: str
    path: Path

    @property
    def place(self) -> str:
        return str(self.path)


def _plain(value) -> bool:
    """A line of printable ASCII, so nothing in it can end a command to the server."""
    return isinstance(value, str) and bool(value.strip()) and value.isascii() and value.isprintable()


def _imap(name: str, given: dict) -> Imap:
    def wrong(words: str) -> Stop:
        return Stop(f"mail.fetch, {name}: {words}")

    for key in ("host", "user"):
        if not _plain(given.get(key)):
            raise wrong(f"{key} is required, in plain letters.")
    if "password" in given:
        raise wrong(
            "a password does not belong in the settings, because they travel with the workspace. "
            "Use password_env or password_command."
        )
    security = given.get("security", "tls")
    if security not in SECURITY:
        raise wrong(f"security must be one of {', '.join(SECURITY)}.")
    if security == "none" and given["host"] not in THIS_COMPUTER:
        raise wrong("security none is only for a program on this computer (127.0.0.1).")
    port = given.get("port", 993 if security == "tls" else 143)
    if not isinstance(port, int) or isinstance(port, bool) or not 0 < port < 65536:
        raise wrong("port must be a number from 1 to 65535.")
    folders = given.get("folders", ["INBOX"])
    if not isinstance(folders, list) or not folders or not all(_plain(f) for f in folders):
        raise wrong("folders must be a list of names in plain letters.")
    env, command = given.get("password_env"), given.get("password_command")
    if (env is None) == (command is None):
        raise wrong("give one of password_env and password_command.")
    if env is not None and not _plain(env):
        raise wrong("password_env must be the name of a variable.")
    if command is not None and not (
        isinstance(command, list)
        and command
        and command[0]
        and all(isinstance(w, str) and "\0" not in w for w in command)
    ):
        raise wrong("password_command must be a list of words.")
    return Imap(
        name,
        given["host"],
        given["user"],
        port,
        security,
        list(dict.fromkeys(folders)),
        env or "",
        command or [],
    )


def _folder(name: str, given: dict, root: Path, source: Path) -> Folder:
    path = given.get("path")
    if not isinstance(path, str) or not path.strip() or "\0" in path:
        raise Stop(f"mail.fetch, {name}: path is required.")
    try:
        real = (root / Path(path).expanduser()).resolve()
    except (OSError, RuntimeError):
        raise Stop(f"mail.fetch, {name}: path cannot be used.") from None
    if real.is_relative_to(source) or source.is_relative_to(real):
        raise Stop(f"mail.fetch, {name}: path and mail.source must be apart from each other.")
    return Folder(name, real)


def boxes(root: Path, given, source: Path) -> list[Imap | Folder]:
    """What is written under `mail.fetch`. Raises Stop for anything that is not understood."""
    if given is None or given == []:
        raise Stop("There is nothing to fetch from. Add mail.fetch to .bregma/workspace.json.")
    if not isinstance(given, list) or not all(isinstance(one, dict) for one in given):
        raise Stop("mail.fetch must be a list of mailboxes.")
    out: list[Imap | Folder] = []
    for one in given:
        name = one.get("id")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise Stop("Each mailbox in mail.fetch needs an id of small letters, digits and dashes.")
        if any(name == other.id for other in out):
            raise Stop(f"Two mailboxes in mail.fetch have the id {name}.")
        if one.get("kind") == "imap":
            out.append(_imap(name, one))
        elif one.get("kind") == "folder":
            out.append(_folder(name, one, root, source))
        else:
            raise Stop(f"mail.fetch, {name}: kind must be imap or folder.")
    return out


def _asked(command: list[str], root: Path) -> str:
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
        raise Problem("password", f"password_command could not be started: {err.strerror}.") from None
    try:
        out, _ = process.communicate(timeout=SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise Problem("password", f"password_command did not end within {SECONDS} seconds.") from None
    if process.returncode:
        raise Problem("password", f"password_command failed with exit code {process.returncode}.")
    return out.decode("utf-8", "replace").split("\n")[0].rstrip("\r")


def password(box: Imap, root: Path) -> str:
    if box.password_env:
        found = os.environ.get(box.password_env, "")
        if not found:
            raise Problem("password", f"The variable {box.password_env} is empty or not set.")
    else:
        found = _asked(box.password_command, root)
        if not found:
            raise Problem("password", "password_command printed nothing.")
    if not found.isprintable():
        raise Problem("password", "The password holds characters that cannot be sent.")
    return found

"""Running git: never a prompt, never without an end, and its failures as sentences."""

import os
import signal
import subprocess
from pathlib import Path

NETWORK_SECONDS = 20
LOCAL_SECONDS = 60
NEEDS = (2, 38)  # `merge-tree --write-tree`
NO_FILE = "0" * 40
# what another git process may have set for itself
FOREIGN = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR", "GIT_PREFIX",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "SSH_ASKPASS", "GIT_ASKPASS",
)  # fmt: skip
REFUSED = (
    "permission denied", "authentication failed", "could not read username", "could not read password",
    "agent refused", "signing failed", "sign_and_send_pubkey", "host key verification", "prompts disabled",
)  # fmt: skip
OFFLINE = ("could not resolve", "connection", "timed out", "unreachable", "unable to access", "network is")


class SyncProblem(Exception):
    def __init__(self, code: str, message: str, files: list[str] | None = None):
        super().__init__(message)
        self.code, self.message, self.files = code, message, files or []


class GitError(Exception):
    def __init__(self, code: int, out: bytes, err: str):
        super().__init__(err)
        self.code, self.out, self.err = code, out, err


def _environment() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in FOREIGN}
    env |= {
        "LC_ALL": "C",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_LITERAL_PATHSPECS": "1",
        "GIT_EDITOR": "true",
        "SSH_ASKPASS_REQUIRE": "never",
        "GCM_INTERACTIVE": "never",
    }
    return env


class Git:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._env = _environment()

    def run(self, *args: str, data: bytes = b"", seconds: float = LOCAL_SECONDS, **env: str) -> bytes:
        """The output. Raises GitError, or SyncProblem when git is missing or does not end."""
        command = ["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.askPass=", *args]
        try:
            process = subprocess.Popen(
                command,
                cwd=self.root,
                env=self._env | env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,  # so that ssh ends with it, and Ctrl-C does not cut it short
            )
        except OSError as err:
            raise SyncProblem("setup", "Git is not installed, so nothing can be synced.") from err
        try:
            out, err = process.communicate(data, timeout=seconds)
        except subprocess.TimeoutExpired as late:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise SyncProblem("failed", "Git did not finish in time.") from late
        if process.returncode:
            raise GitError(process.returncode, out, err.decode("utf-8", "replace").strip())
        return out

    def text(self, *args: str, **how) -> str:
        return os.fsdecode(self.run(*args, **how)).strip()

    def says(self, *args: str) -> bool:
        """For commands that answer with 0 or 1."""
        try:
            self.run(*args)
            return True
        except GitError as err:
            if err.code == 1:
                return False
            raise

    def network(self, *args: str) -> None:
        env = {}
        if "GIT_SSH_COMMAND" not in self._env and "GIT_SSH" not in self._env:
            ssh = self._ssh()
            env["GIT_SSH_COMMAND"] = f"{ssh} -oBatchMode=yes -oConnectTimeout=10"
        try:
            self.run(*args, seconds=NETWORK_SECONDS, **env)
        except SyncProblem as err:
            if err.code != "failed":
                raise
            raise SyncProblem(
                "offline",
                f"The other copy did not answer within {NETWORK_SECONDS} seconds. "
                "If a password manager holds the key, it may be locked.",
            ) from err

    def _ssh(self) -> str:
        try:
            return self.text("config", "--get", "core.sshCommand") or "ssh"
        except GitError:
            return "ssh"


def failure(err: GitError) -> SyncProblem:
    """What a failed fetch or push means for the person."""
    words = err.err.lower()
    if any(w in words for w in REFUSED):
        return SyncProblem(
            "refused",
            "The other copy refused the sign-in. If a password manager holds the key, unlock it.",
        )
    if any(w in words for w in OFFLINE):
        return SyncProblem("offline", "The other copy cannot be reached.")
    return unknown(err)


def unknown(err: GitError) -> SyncProblem:
    if "index.lock" in err.err or "cannot lock ref" in err.err:
        return SyncProblem("busy", "Another program is using git in this folder. It is tried again later.")
    lines = [line for line in err.err.splitlines() if line.strip()]
    return SyncProblem("failed", f"Git says: {lines[-1].strip()[:200]}" if lines else "Git failed.")

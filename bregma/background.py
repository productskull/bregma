"""A run in the background: one at a time, what it is doing, and starting it from the page.

It is a process of its own, so it goes on when the browser or the server ends. Its lock, its progress
and its log are in the private folder of the workspace on this computer."""

import contextlib
import fcntl
import json
import os
import subprocess
import threading
import time
from pathlib import Path

from . import store


class Busy(Exception):
    """Another run is going on."""


class Job:
    def __init__(self, state: Path, name: str):
        self.state, self.name = state, name
        self.said = state / f"{name}-run.json"

    @contextlib.contextmanager
    def only_one(self):
        fd = self._lock()
        if fd is None:
            raise Busy("Another run is going on.")
        try:
            yield
        finally:
            os.close(fd)

    def _lock(self) -> int | None:
        fd = os.open(self.state / f"{self.name}.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            os.close(fd)
            return None

    def is_running(self) -> bool:
        fd = self._lock()
        if fd is None:
            return True
        os.close(fd)
        return False

    def progress(self) -> dict:
        try:
            data = json.loads(self.said.read_bytes())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def tell(self, **news) -> None:
        with store.open_dir(self.state.resolve()) as fd:
            store.write_atomic(fd, self.said.name, store.dumps(self.progress() | news))


class Starter:
    """Starts one command for one job, unless it is running."""

    def __init__(self):
        self._lock = threading.Lock()

    def start(self, job: Job, command: list[str]) -> bool:
        """False when a run is going on already."""
        with self._lock:
            if job.is_running():
                return False
            log = os.open(job.state / f"{job.name}-run.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                done = subprocess.Popen(
                    command, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True
                )
            finally:
                os.close(log)
            threading.Thread(target=done.wait, daemon=True).start()
            # the answer should already show it
            until = time.monotonic() + 5
            while time.monotonic() < until and done.poll() is None and not job.is_running():
                time.sleep(0.05)
            return True

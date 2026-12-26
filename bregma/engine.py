"""The one place that calls Claude Code: without a window, in one folder, with the tools it is given.

Never with commands, the web or connectors. The words of its failures are for the person."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

TIMEOUT = 20 * 60
FILES = "Read,Write,Edit,Glob,Grep"
NOTHING = ""  # it sees only the prompt
SIGNED_OUT = re.compile(r"log ?in|sign(ed)? ?(in|out)|oauth|authenticat|api key", re.IGNORECASE)
USED_UP = re.compile(r"limit|quota|credit|overloaded", re.IGNORECASE)
USUAL = ("~/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude")


class Stop(Exception):
    """Claude Code cannot be used now, for this or for anything else."""


class Failed(Exception):
    """No answer to this one question."""


def find() -> str:
    for path in (shutil.which("claude"), *(os.path.expanduser(p) for p in USUAL)):
        if path and os.access(path, os.X_OK):
            return path
    raise Stop("Claude Code was not found on this computer.")


def ask(folder: Path, model: str, prompt: str, schema: dict, tools: str = NOTHING) -> dict:
    """Lets the model work in `folder`. Its answer in the shape of `schema`."""
    command = [
        find(), "-p",
        "--restricted", "--strict-mcp-config",  # no settings, commands, web or connectors
        "--permission-prompts", "none", "--permission-mode", "acceptEdits",
        "--tools", tools,
        "--model", model,
        "--no-session-persistence",
        "--output-format", "json", "--json-schema", json.dumps(schema),
    ]  # fmt: skip
    # with a key in the environment Claude Code would use that instead of its sign-in
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDECODE")}
    try:
        done = subprocess.run(
            command, cwd=folder, input=prompt.encode(), capture_output=True, env=env, timeout=TIMEOUT
        )
    except subprocess.TimeoutExpired:
        raise Failed("Claude Code took longer than 20 minutes.") from None
    return _answer(done.stdout, done.stderr, done.returncode)


def _answer(out: bytes, err: bytes, code: int) -> dict:
    try:
        data = json.loads(out)
        data = data[-1] if isinstance(data, list) else data
        failed, words = data["is_error"], str(data.get("result") or "")
        answer = data.get("structured_output")
    except (ValueError, KeyError, TypeError, IndexError):
        failed, answer = True, None
        words = (err or out).decode("utf-8", "replace").strip()
    if not failed and isinstance(answer, dict):
        return answer
    if "unknown option" in words:
        raise Stop("This version of Claude Code is too old. Update it with: claude update")
    if failed and USED_UP.search(words):
        raise Stop("The allowance of Claude Code is used up for now. Nothing is lost, try again later.")
    if failed and SIGNED_OUT.search(words):
        raise Stop("Claude Code is not signed in. Run claude in a terminal and sign in.")
    raise Failed(f"Claude Code gave no usable answer (exit code {code}).")

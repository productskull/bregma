"""Reading the tools of a workspace. Nothing here runs anything."""

import datetime as dt
import hashlib
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .. import store, workspace
from . import NoTool, ToolError

FILE = "tool.json"
DATA = "data"  # what a tool keeps for itself; changing it needs no new yes
ID = re.compile(r"[a-z][a-z0-9-]{0,39}")
INPUT = re.compile(r"[a-z][a-z0-9_]{0,39}")
TYPES = ("text", "number", "date", "choice")
PAGE = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}\.html")
PAGE_DATA = "page.json"  # in data/, what the page of a tool gets
KEYS = {"schema", "name", "about", "run", "inputs", "home", "seconds", "page"}
MOST_FILES, MOST_BYTES = 500, 50 * 1024 * 1024
LONGEST = 3600
MAX_TEXT = 20_000
MAX_PAGE = 5 * 1024 * 1024


@dataclass
class Input:
    id: str
    label: str
    type: str = "text"
    needed: bool = False
    default: str = ""
    choices: list[str] = field(default_factory=list)


@dataclass
class Tool:
    id: str
    folder: Path
    name: str
    about: str = ""
    run: list[str] = field(default_factory=list)  # without it a skill fills the card
    inputs: list[Input] = field(default_factory=list)
    home: bool = False
    seconds: int = 120
    page: str = ""  # a file with a page of its own
    problem: str = ""


def home(root: Path) -> Path | None:
    """The folder with the tools, where there is one."""
    return workspace.load(root).folders["tools"].real


def every(root: Path) -> list[Tool]:
    base = home(root)
    if base is None:
        return []
    out = []
    for path in sorted(base.iterdir()):
        if ID.fullmatch(path.name) and path.is_dir() and not path.is_symlink() and (path / FILE).exists():
            out.append(_read(path))
    return out


def get(root: Path, tool_id: str) -> Tool:
    """The id is looked up among the folders that are there, never made into a path."""
    for tool in every(root):
        if tool.id == tool_id:
            return tool
    raise NoTool(f"There is no tool {tool_id[:40]}.")


def _read(folder: Path) -> Tool:
    try:
        path = folder / FILE
        if path.is_symlink() or path.stat().st_size > store.MAX_JSON:
            raise ToolError(f"{FILE} is not a plain small file.")
        return _parse(folder, store.loads(path.read_bytes()))
    except ToolError as err:
        words = str(err)
    except ValueError as err:
        words = f"{FILE} is not JSON: {err}"
    except OSError:
        words = f"{FILE} cannot be read."
    return Tool(folder.name, folder, folder.name, problem=words)


def _parse(folder: Path, data) -> Tool:
    if not isinstance(data, dict):
        raise ToolError(f"{FILE} must be an object.")
    if unknown := set(data) - KEYS:
        raise ToolError(f"{FILE} does not take {sorted(unknown)[0][:40]!r}.")
    if data.get("schema") != 1:
        raise ToolError(f"schema in {FILE} must be 1.")
    name = workspace.short_text(data.get("name"), 60)
    about = workspace.short_text(data.get("about"), 300)
    if not name or not about:
        raise ToolError(f"{FILE} needs a short name, and one sentence as about.")
    run = data.get("run", [])
    if not isinstance(run, list) or not all(isinstance(w, str) and w and "\0" not in w for w in run):
        raise ToolError('run must be a list of words, like ["python3", "run.py"].')
    seconds, on_home = data.get("seconds", 120), data.get("home", False)
    if type(seconds) is not int or not 1 <= seconds <= LONGEST:
        raise ToolError(f"seconds must be a whole number from 1 to {LONGEST}.")
    if not isinstance(on_home, bool):
        raise ToolError("home must be true or false.")
    page = data.get("page", "")
    if page and not (isinstance(page, str) and PAGE.fullmatch(page) and (folder / page).is_file()):
        raise ToolError('page must be a file beside it, like "page.html".')
    given = data.get("inputs", [])
    if not isinstance(given, list) or len(given) > 20:
        raise ToolError("inputs must be a list of at most 20.")
    inputs = [_input(one) for one in given]
    if len({i.id for i in inputs}) != len(inputs):
        raise ToolError("Two inputs have the same id.")
    if inputs and not run:
        raise ToolError("inputs are only of use with run.")
    return Tool(folder.name, folder, name, about, run, inputs, on_home, seconds, page or "")


def _input(data) -> Input:
    if not isinstance(data, dict) or set(data) - {"id", "label", "type", "needed", "default", "choices"}:
        raise ToolError("An input takes id, label, type, needed, default and choices.")
    one = Input(
        data.get("id"), workspace.short_text(data.get("label"), 80), data.get("type", "text"),
        data.get("needed", False), data.get("default", ""), data.get("choices", []),
    )  # fmt: skip
    if not isinstance(one.id, str) or not INPUT.fullmatch(one.id):
        raise ToolError("The id of an input is small letters, digits and _.")
    if not one.label or one.type not in TYPES or not isinstance(one.needed, bool):
        raise ToolError(f"The input {one.id} needs a label, and a type out of {', '.join(TYPES)}.")
    texts = isinstance(one.choices, list) and all(workspace.short_text(c, 80) for c in one.choices)
    if not texts or (one.type == "choice") != bool(one.choices):
        raise ToolError(f"The input {one.id}: a choice needs choices, the other types have none.")
    if not isinstance(one.default, str):
        raise ToolError(f"The default of {one.id} must be text, also for a number.")
    if one.default:
        value(one, one.default)
    return one


def value(one: Input, given: str):
    """What the tool gets for this text. Raises ToolError."""
    text = given.strip()
    if not text:
        if one.needed:
            raise ToolError(f"{one.label} is missing.")
        return None
    if len(text) > MAX_TEXT:
        raise ToolError(f"{one.label} is too long.")
    if one.type == "choice" and text not in one.choices:
        raise ToolError(f"{one.label} must be one of {', '.join(one.choices)}.")
    try:
        if one.type == "date":
            return dt.date.fromisoformat(text).isoformat()
        if one.type == "number":
            number = float(text)
            if not math.isfinite(number):
                raise ValueError
            return int(number) if number.is_integer() else number
    except ValueError:
        what = "a day like 2030-03-10" if one.type == "date" else "a number"
        raise ToolError(f"{one.label} must be {what}.") from None
    return text


def values(tool: Tool, given: dict) -> dict:
    if unknown := set(given) - {one.id for one in tool.inputs}:
        raise ToolError(f"{tool.name} has no input {sorted(unknown)[0][:40]}.")
    if not all(isinstance(v, str) for v in given.values()):
        raise ToolError("Every input is given as text.")
    return {one.id: value(one, given.get(one.id, one.default)) for one in tool.inputs}


# What a yes is about ---------------------------------------------------------------------------


def files(tool: Tool) -> dict[str, bytes]:
    """Everything of the tool that decides what it does: all but its data and hidden files."""
    out, size = {}, 0
    for path in sorted(tool.folder.rglob("*")):
        name = path.relative_to(tool.folder)
        if name.parts[0] == DATA or any(p.startswith(".") or p == "__pycache__" for p in name.parts):
            continue
        if path.is_symlink():
            raise ToolError(f"{name} is a link. A tool holds only its own files.")
        if not path.is_file():
            continue
        size += path.stat().st_size
        if len(out) >= MOST_FILES or size > MOST_BYTES:
            raise ToolError("The tool is too large: at most 500 files and 50 MB. Large data goes into data/.")
        out[name.as_posix()] = path.read_bytes()
    return out


def mark(tool: Tool) -> str:
    """Changes with every file of the tool."""
    whole = hashlib.sha256()
    for name, data in files(tool).items():
        whole.update(f"{hashlib.sha256(data).hexdigest()} {name}\n".encode())
    return whole.hexdigest()


def _small(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise NoTool(f"There is no {path.name}.")
    with path.open("rb") as file:
        data = file.read(MAX_PAGE + 1)
    if len(data) > MAX_PAGE:
        raise ToolError(f"{path.name} is too large: at most 5 MB.")
    return data


def page(tool: Tool) -> str:
    """What the page of a tool holds."""
    if not tool.page:
        raise NoTool(f"{tool.name} has no page.")
    return _small(tool.folder / tool.page).decode("utf-8", "replace")


def page_data(tool: Tool):
    """What the tool left for its page, or None."""
    try:
        return store.loads(_small(tool.folder / DATA / PAGE_DATA))
    except NoTool:
        return None
    except ValueError as err:
        raise ToolError(f"{DATA}/{PAGE_DATA} is not JSON: {err}") from None

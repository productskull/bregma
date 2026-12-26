"""A new tool that works from the first run on, to be changed into what is wanted."""

import json
from pathlib import Path

from . import ToolError
from .describe import DATA, FILE, ID, home

RUN = '''"""{about}"""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ["BREGMA_WORKSPACE"])  # the workspace: read what you need
DATA = Path(os.environ["BREGMA_TOOL_DATA"])  # the only folder this tool writes in


def bregma(*words, text=None):
    """Tasks, the inbox of the wiki and so on. What it complains about goes to standard error."""
    command = ["bregma", *words]
    done = subprocess.run(command, cwd=ROOT, input=text, stdout=subprocess.PIPE, text=True, check=True)
    return done.stdout


def day(iso):
    return f"{{iso[8:10]}}.{{iso[5:7]}}.{{iso[:4]}}"


def main():
    told = json.load(sys.stdin)
    inputs = told["inputs"]
    tasks = json.loads(bregma("task", "list", "--json", "--focus", "week"))["tasks"]
    most = 5 if inputs["most"] is None else int(inputs["most"])  # None: left empty
    if most < 1:
        sys.exit("At most must be 1 or more.")  # what went wrong, for the person
    rows = [{{"text": t["title"], "about": [day(t["due"])] if t["due"] else []}} for t in tasks[:most]]
    card = {{
        "title": "{name}",
        "numbers": [["This week", str(len(tasks))]],
        "sections": [{{"title": "First", "rows": rows, "more": len(tasks) - len(rows)}}] if rows else [],
        "empty": "Nothing this week.",
    }}
    # what a person should read goes to standard output as one card, everything else to standard error
    print(json.dumps(card, ensure_ascii=False))


main()
'''


def new(root: Path, tool_id: str, name: str, about: str, script: bool = True) -> Path:
    if not ID.fullmatch(tool_id):
        raise ToolError("The id is small letters, digits and hyphens, and starts with a letter.")
    base = home(root)
    if base is None:
        raise ToolError("This workspace has no folder for tools. bregma setup makes it.")
    clean = [" ".join(t.replace('"', "'").replace("\\", " ").split()) for t in (name, about)]
    if not all(clean) or len(clean[0]) > 60 or len(clean[1]) > 300:
        raise ToolError("It needs a name of at most 60 letters and one sentence that says what it does.")
    folder = base / tool_id
    try:
        folder.mkdir()
    except FileExistsError:
        raise ToolError(f"{tool_id} is there already.") from None
    (folder / DATA).mkdir()
    made = {"schema": 1, "name": clean[0], "about": clean[1], "home": True}
    if script:
        most = {"id": "most", "label": "At most", "type": "number", "default": "5"}
        made |= {"run": ["python3", "run.py"], "seconds": 60, "inputs": [most]}
        (folder / "run.py").write_text(RUN.format(name=clean[0], about=clean[1]), "utf-8")
    (folder / FILE).write_text(json.dumps(made, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return folder

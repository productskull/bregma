"""A garden with a wiki, and a stand-in for Claude Code that does what a test tells it."""

import json

from bregma.wiki.place import Place
from bregma.wiki.run import Run

PLOT = "projects/pond.md"


def start(garden, **settings):
    for name in ("inbox", "wiki", "sources"):
        (garden / name).mkdir(exist_ok=True)
    (garden / ".bregma").mkdir(exist_ok=True)
    (garden / ".bregma/workspace.json").write_text(json.dumps({"person": "Robin", **settings}))
    return Place(garden)


def drop(garden, name, text):
    path = garden / "inbox" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    return path


class Model:
    """Each step is a function of the working copy. It changes pages and may return more fields."""

    def __init__(self, *steps):
        self.steps, self.prompts, self.seen = list(steps), [], []

    def __call__(self, folder, model, prompt, schema):
        self.prompts.append(prompt)
        self.seen.append({p.relative_to(folder).as_posix(): p.read_text() for p in folder.rglob("*.md")})
        empty = {k: [] for k in ("facts", "left_out", "conflicts", "heard", "places")}
        step = self.steps.pop(0) if self.steps else lambda copy: {}
        copy = Copy(folder)
        more = step(copy) or {}
        return {"title": "", "date": "", "from": "", "summary": "", **empty, "facts": copy.facts, **more}


class Copy:
    def __init__(self, folder):
        self.folder, self.facts = folder, []
        source = folder / "source.md"
        self.id = source.read_text().splitlines()[0].removeprefix("Id: ") if source.exists() else ""

    def page(self, name, *lines, title="Pond", about="The new pond.", head="Status"):
        """Lines are (text, quote) for new ones, or text with its ids for old ones."""
        rows = []
        for line in lines:
            if isinstance(line, tuple):
                rows.append(f"- {line[0]} [^{self.id}]")
                self.facts.append({"page": name, "line": line[0], "quote": line[1]})
            else:
                rows.append(f"- {line}")
        path = self.folder / "wiki" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {title}\n\n{about}\n\n## {head}\n\n" + "\n".join(rows) + "\n")

    def text(self, name=PLOT):
        return (self.folder / "wiki" / name).read_text()


def run(garden, *steps, **options):
    model = Model(*steps)
    entries = Run(Place(garden), model).go(**options)
    return entries, model


def page(garden, name=PLOT):
    return (garden / "wiki" / name).read_text()


def first(garden, name="plan.md"):
    """One source processed: the pond gets four frogs."""
    drop(garden, name, "---\ndate: 2030-03-01\nfrom: Kim\n---\nThe pond gets four frogs and 3 fish.\n")
    entries, _ = run(garden, lambda c: c.page(PLOT, ("The pond gets 4 frogs.", "gets four frogs")))
    return entries[0]

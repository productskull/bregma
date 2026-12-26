"""A page as title, sentence, sections and lines: reading it, writing it, comparing two of them."""

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from .place import shown

EARLIER = "Earlier"
FOLDERS = ("people", "projects", "products", "market")
ROOT_PAGES = ("how-we-work.md", "glossary.md")
INDEX = "index.md"
SAME_MATTER = 0.4
NAME = re.compile(rf"(?:(?:{'|'.join(FOLDERS)})/)?[a-z0-9][a-z0-9-]{{0,79}}\.md")
SOURCE_ID = re.compile(r"s-[0-9a-f]{8}")
REF = r"\[\^(s-[0-9a-f]{8})\]"
LINE = re.compile(rf"^- (?P<text>.+?)\s*(?P<refs>(?:{REF}[ ,]*)+)(?P<tail>Until \d\d\.\d\d\.\d{{4}}\.)?$")
NOTE = re.compile(r"^\[\^[^\]]+\]:")
AS_OF = re.compile(r"^As of \d\d\.\d\d\.\d{4}$")


@dataclass
class Line:
    text: str
    refs: list[str] = field(default_factory=list)
    tail: str = ""


@dataclass
class Page:
    title: str = ""
    about: str = ""
    sections: list[tuple[str, list[Line]]] = field(default_factory=list)

    def lines(self) -> list[tuple[str, Line]]:
        """The lines that count today, with their section."""
        return [(name, line) for name, lines in self.sections if name != EARLIER for line in lines]

    def earlier(self) -> list[Line]:
        return next((lines for name, lines in self.sections if name == EARLIER), [])

    def section(self, name: str) -> list[Line]:
        for known, lines in self.sections:
            if known == name:
                return lines
        lines: list[Line] = []
        at = len(self.sections)
        if name != EARLIER and at and self.sections[-1][0] == EARLIER:
            at -= 1
        self.sections.insert(at, (name, lines))
        return lines

    def drop(self, text: str) -> tuple[str, int, Line] | None:
        """Takes a line out. (section, place in it, line)."""
        for name, lines in self.sections:
            if name != EARLIER:
                for i, line in enumerate(lines):
                    if line.text == text:
                        return name, i, lines.pop(i)
        return None

    def empty(self) -> bool:
        return not any(lines for _, lines in self.sections)


def plain_line(raw: str) -> tuple[str, list[str], str]:
    match = LINE.match(raw)
    if not match:
        return raw.removeprefix("- ").strip(), [], ""
    return match["text"].strip(), list(dict.fromkeys(re.findall(REF, match["refs"]))), match["tail"] or ""


def parse(text: str, by_hand: bool = False) -> tuple[Page, list[str]]:
    """The page, and the lines that do not belong on one. Text a person typed becomes a list line."""
    page, wrong = Page(), []
    section: list[Line] | None = None
    for raw in text.lstrip("\ufeff").splitlines():
        raw = raw.rstrip()
        if not raw or NOTE.match(raw) or AS_OF.match(raw):
            continue
        if raw.startswith("# ") and not page.title:
            page.title = raw[2:].strip()
        elif raw.startswith("## ") and raw[3:].strip():
            section = page.section(raw[3:].strip())
        elif raw.startswith("- "):
            section = page.section("") if section is None else section
            section.append(Line(*plain_line(raw)))
        elif not page.about and section is None and page.title and raw[0] not in "#-*>|`":
            page.about = raw
        elif by_hand:
            section = page.section("") if section is None else section
            section.append(Line(*plain_line("- " + raw.lstrip("#*->| \t"))))
        else:
            wrong.append(raw)
    return page, wrong


def bare(page: Page) -> str:
    """The page as the model sees it: nothing that code writes."""
    parts = [f"# {page.title}", page.about]
    for name, lines in page.sections:
        if name == EARLIER:
            continue
        if name:
            parts.append(f"## {name}")
        parts.append("\n".join(f"- {line.text} {refs(line)}".rstrip() for line in lines))
    return "\n\n".join(p for p in parts if p) + "\n"


def refs(line: Line) -> str:
    return "".join(f"[^{ref}]" for ref in line.refs)


def as_of(page: Page, known: dict[str, dict]) -> str:
    """The newest date of its sources. One without a date says nothing about how fresh the page is."""
    return max((known[r]["date"] for _, x in page.lines() for r in x.refs if r in known), default="")


def _words(text: str) -> str:
    """A title inside a link."""
    return re.sub(r"[\[\]()<>`\\]", " ", text).strip() or "Untitled"


def render(page: Page, path: str, known: dict[str, dict], wiki: Path) -> str:
    parts = [f"# {page.title}"]
    if day := as_of(page, known):
        parts.append(f"As of {shown(day)}")
    parts.append(page.about)
    used: list[str] = []
    for name, lines in sorted(page.sections, key=lambda s: s[0] == EARLIER):
        if not lines:
            continue
        if name:
            parts.append(f"## {name}")
        parts.append("\n".join(f"- {x.text} {refs(x)} {x.tail}".rstrip() for x in lines))
        used += [ref for line in lines for ref in line.refs]
    notes = []
    up = "../" * (len(Path(path).parts) - 1)
    for ref in dict.fromkeys(used):
        if ref not in known:
            continue
        one = known[ref]
        where = Path(one["main"])
        link = up + "/".join([".."] * len(wiki.parts) + list(where.parts))
        date = shown(one["date"]) or "no date"
        notes.append(f"[^{ref}]: [{_words(one['title'])}, {date}]({link.replace(' ', '%20')})")
    return "\n\n".join(p for p in [*parts, "\n".join(notes)] if p) + "\n"


def compare(old: Page, new: Page) -> list[dict]:
    """What changed between two versions, a gone line paired with the one in its place."""
    a, b = old.lines(), new.lines()
    kept = {x.text for _, x in a} & {x.text for _, x in b}
    out: list[dict] = []

    def say(kind: str, section: str, before: str = "", after: str = "") -> None:
        out.append({"section": section, "kind": kind, "old": before, "new": after})

    texts = [[x.text for _, x in side] for side in (a, b)]
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, *texts, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        gone = [(s, x.text) for s, x in a[i1:i2] if x.text not in kept]
        come = [(s, x.text) for s, x in b[j1:j2] if x.text not in kept]
        for section, after in come:
            # its predecessor is the gone line it shares most words with, if they speak of the same
            best = max(gone, key=lambda g: _alike(g[1], after), default=None)
            if best and _alike(best[1], after) >= SAME_MATTER:
                gone.remove(best)
                say("replaced", section, best[1], after)
            else:
                say("added", section, "", after)
        for section, before in gone:
            say("removed", section, before)
    return out


def _alike(a: str, b: str) -> float:
    """How many of their words two lines share."""
    one, other = (set(re.findall(r"\w{3,}", x.casefold())) for x in (a, b))
    return len(one & other) / (min(len(one), len(other)) or 1)


def index(pages: dict[str, Page]) -> str:
    """Every page in one line."""
    parts = ["# Index", "Written by Bregma. Start here, then open the page."]
    for folder in ("", *FOLDERS):
        rows = [
            f"- [{_words(page.title)}]({path}): {page.about or 'No description.'}"
            for path, page in sorted(pages.items())
            if (path.rpartition("/")[0]) == folder
        ]
        if rows:
            parts += [f"## {folder.capitalize() if folder else 'General'}", "\n".join(rows)]
    return "\n\n".join(parts) + "\n"

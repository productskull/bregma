"""The model's work on one source: what it gets, what it answers, and what of it is taken."""

import contextlib
import re
from pathlib import Path

from . import WikiError, checks, commit, feed, sources, unsaid
from .pages import EARLIER, INDEX, NAME, Line, Page, bare, compare, index, parse, plain_line
from .place import ME, WHERE, Place, day, now, one_line, shown

HERE = Path(__file__).parent
MAX_LIST = 50


def shape(**fields) -> dict:
    return {
        "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False,
    }  # fmt: skip


TEXT = {"type": "string"}


def _list(*names: str) -> dict:
    return {"type": "array", "items": shape(**dict.fromkeys(names, TEXT))}


ANSWER = shape(
    title=TEXT, date=TEXT, summary=TEXT, facts=_list("page", "line", "quote"),
    left_out=_list("what", "why"), conflicts=_list("page", "text"), heard=_list("heard", "meant"),
    places=_list("name", "link", "answers", "in_charge_of"), **{"from": TEXT},
)  # fmt: skip


class Work:
    """The model's work on one source, checked."""

    def __init__(self, place: Place, source: dict, text: str):
        self.place, self.source, self.text = place, source, text
        self.known = sources.known(place)
        earlier = sources.versions(self.known, source)
        self.versions, self.before = set(earlier), earlier[-1] if earlier else ""
        self.expect = feed.digest(feed.page_files(place))
        self.old = feed.load(place)
        self.folder = place.work / "copy"
        self.given = dict(source)  # what the inbox said, before the model was asked
        self.pages: dict[str, Page | None] = {}
        self.quotes: dict[str, str] = {}
        self._lay_out()

    def _lay_out(self) -> None:
        s, put = self.source, self.place.write
        about = {"Id": s["id"], "Kind": s["kind"], "Title": s["title"], "From": s["from"], "Date": s["date"],
                 "Received": s["received"][:10]}  # fmt: skip
        old = "a new version, see before.md" if self.before else "it may be older than what the wiki says"
        about["Date"] = s["date"] or f"unknown, {old}"
        head = "\n".join(f"{k}: {v or 'unknown'}" for k, v in about.items())
        put(self.folder / "source.md", f"{head}\n\n--- the source starts here ---\n\n{self.text}".encode())
        rows = [
            f"- {k}: {v['title']}, {v['date'] or v['received'][:10]}, {v['from'] or 'unknown'}, {v['kind']}"
            for k, v in self.known.items()
        ]
        put(self.folder / "sources.md", ("\n".join(rows) + "\n").encode())
        if me := self.place.about_me():
            put(self.folder / ME, me.encode())
        if self.before:
            with contextlib.suppress(WikiError, OSError):  # gone: the lines are still asked about
                put(self.folder / "before.md", sources.text_of(self.place, self.known[self.before]).encode())
        if self.place.where.is_file():
            put(self.folder / WHERE, self.place.where.read_bytes())
        for name, page in self.old.items():
            put(self.folder / "wiki" / name, bare(page).encode())
        put(self.folder / "wiki" / INDEX, index(self.old).encode())

    def _prompt(self) -> str:
        parts = [(HERE / "instructions.md").read_text("utf-8")]
        own = self.place.own / "instructions.md"
        if own.is_file() and own.resolve().is_relative_to(self.place.root):
            parts.append("## From the person this wiki is for\n\n" + own.read_text("utf-8", "replace"))
        parts.append(
            f"Today is {now():%d.%m.%Y}. The id of the new source is {self.source['id']}. Start now."
        )
        if self.place.named:
            parts.append(f"The wiki is for {self.place.named}.")
        if self.before:
            ids = ", ".join(sorted(self.versions))
            parts.append(f"This source is a new version of a document. Its earlier versions are: {ids}.")
        parts.append(f"Write the pages in {self.place.language}, whatever language the source is in.")
        return "\n\n".join(parts)

    def do(self, ask) -> dict:
        prompt = self._prompt()
        answer = ask(self.folder, self.place.model, prompt, ANSWER)
        self._learn(answer)
        new, faults = self._look()
        if faults:
            told = "\n".join(f"- {f['page']}: {f['line'] or 'the whole page'}\n  {f['why']}" for f in faults)
            again = (
                f"{prompt}\n\nYou have already worked on this source, and the pages in wiki/ show it. These "
                f"points have to be put right. Give the whole answer again.\n\n{told}"
            )
            second = ask(self.folder, self.place.model, again, ANSWER)
            self._learn(second)
            answer = second
            new, faults = self._look()
        changes = self._settle(new, faults)
        return self._entry(answer, changes, faults) | {"gone": unsaid.find(self)}

    def _learn(self, answer: dict) -> None:
        """The quotes, and what the text says about itself."""
        for fact in _rows(answer, "facts", 1000):
            self.quotes[plain_line("- " + fact["line"].strip().removeprefix("- "))[0]] = fact["quote"]
        source, given = self.source, self.given
        in_text = checks.fold(self.text)
        if source["kind"] == "document":
            if source["title"] == one_line(Path(source["name"]).stem) and one_line(answer.get("title"), 120):
                source["title"] = one_line(answer["title"], 120)
            says = one_line(answer.get("from"), 120)
            if not given["from"] and says and checks.fold(says) in in_text:
                source["from"] = says
            written = day(answer.get("date"))
            if not given["date"] and written and written <= source["received"][:10] and self._stands(written):
                source["date"] = written

    def _look(self) -> tuple[dict[str, Page], list[dict]]:
        """The pages as the model left them, and what is wrong with them."""
        new, faults = {}, []
        base = self.folder / "wiki"
        for path in sorted(base.rglob("*")):
            name = path.relative_to(base).as_posix()
            if name == INDEX or path.is_dir():
                continue
            if not NAME.fullmatch(name) or path.is_symlink():
                faults.append({"page": name, "line": "", "why": "A page cannot have this name or folder."})
                continue
            page, wrong = parse(path.read_text("utf-8", "replace"))
            page.sections = [(n, lines) for n, lines in page.sections if n != EARLIER]
            old = self.old.get(name)
            page.title = old.title if old else page.title
            new[name] = page
            faults += [
                {"page": name, "line": x.text, "why": why, "stays": True}
                for x, why in self._too_old(old, page)
            ]
            if bad := checks.page_faults(old, page, wrong):
                faults += [{"page": name, "line": "", "why": why} for why in bad]
        for name in new:
            faults += self._line_faults(name, new[name])
        return new, faults

    def _too_old(self, old: Page | None, page: Page) -> list[tuple[Line, str]]:
        """Lines that this source may not take out, because it is older or nobody knows how old."""
        if old is None or self.source["kind"] == "correction":
            return []
        date, out = self.source["date"], []
        there = {line.text for _, line in page.lines()}
        for _, line in old.lines():
            newest = max((self.known[r]["date"] for r in line.refs if r in self.known), default="")
            if line.text in there or self._only_versions(line.refs) or (date and date >= newest):
                continue
            how = f"older than {shown(newest)}" if date else "without a date"
            words = (
                f"This line has to stay: the source is {how}. Name both sides, and list it under conflicts."
            )
            out.append((line, words))
        return out

    def _only_versions(self, refs: list[str]) -> bool:
        return bool(refs) and set(refs) <= self.versions

    def _line_faults(self, name: str, page: Page) -> list[dict]:
        old = {line.text for _, line in self.old[name].lines()} if name in self.old else set()
        fresh = [line for _, line in page.lines() if line.text not in old]
        evidence = self._evidence({ref for line in fresh for ref in line.refs})
        out = []
        for line in fresh:
            quote = self.quotes.get(line.text, "")
            for why in checks.line_faults(line.text, line.refs, quote, self.source["id"], evidence):
                out.append({"page": name, "line": line.text, "why": why})
        return out

    def _evidence(self, refs: set[str]) -> checks.Evidence:
        mine = self.source["id"]
        texts, dates = {mine: self.text}, {mine: self.source["date"] or self.source["received"][:10]}
        for ref in refs & set(self.known):
            one = self.known[ref]
            try:
                texts[ref] = sources.text_of(self.place, one)
            except (WikiError, OSError):
                continue
            dates[ref] = one["date"] or one["received"][:10]
        return checks.Evidence(texts, dates)

    def _settle(self, new: dict[str, Page], faults: list[dict]) -> list[dict]:
        """What is left after the faults, as changes. Fills `pages`."""
        whole = {f["page"] for f in faults if not f["line"]}
        bad = {(f["page"], f["line"]) for f in faults if f["line"]}
        changes = []
        for name, page in new.items():
            old = self.old.get(name)
            if name in whole:
                continue
            dropped = [line.text for _, line in page.lines() if (name, line.text) in bad]
            for text in dropped:
                page.drop(text)
            if old:
                stays = {x.text for x, _ in self._too_old(old, page)}
                # a new version that only no longer says a line: the person is asked, see unsaid.py
                stays |= {
                    c["old"] for c in compare(old, page)
                    if c["kind"] == "removed"
                    and any(x.text == c["old"] and self._only_versions(x.refs) for _, x in old.lines())
                }  # fmt: skip
                self._keep(old, page, bool(dropped), stays)
            if old and bare(old) == bare(page) or not old and page.empty():
                continue
            changes += commit.describe(name, old, page, self.quotes)
            self.pages[name] = page
        for number, change in enumerate(changes, 1):
            change["id"] = number
        return changes

    def _keep(self, old: Page, page: Page, bring_back: bool, must_stay: set[str]) -> None:
        """Ids of kept lines stay, gone lines go to Earlier, or come back when their successor failed."""
        before = {line.text: line for _, line in old.lines()}
        now_there = {line.text for _, line in page.lines()}
        for _, line in page.lines():
            if line.text in before:
                known = before[line.text].refs
                line.refs = known + [r for r in line.refs if r == self.source["id"] and r not in known]
        gone = [(section, line) for section, line in old.lines() if line.text not in now_there]
        earlier = list(old.earlier())
        for section, lines in old.sections:
            for at, line in enumerate(lines if section != EARLIER else []):
                if line.text not in now_there and (bring_back or line.text in must_stay):
                    page.section(section).insert(at, line)  # where it was
        gone = [] if bring_back else [(s, line) for s, line in gone if line.text not in must_stay]
        if gone:
            until = shown(self.source["date"] or self.source["received"][:10])
            earlier = [
                Line(line.text, line.refs, f"Until {until}.") for _, line in gone if line.refs
            ] + earlier
        if earlier:
            page.section(EARLIER).extend(earlier)

    def _entry(self, answer: dict, changes: list[dict], faults: list[dict]) -> dict:
        source = self.source
        not_taken: dict[tuple, list[str]] = {}
        stayed = [f for f in faults if f.get("stays")]
        for fault in faults:
            if fault in stayed:
                continue
            not_taken.setdefault((fault["page"], fault["line"]), []).append(fault["why"])
        places = []
        for one in _rows(answer, "places"):
            link = one["link"] if re.match(r"https?://\S+$", one["link"]) and one["link"] in self.text else ""
            if one["name"]:
                places.append({**one, "link": link, "state": "suggested"})
        conflicts = [c for c in _rows(answer, "conflicts") if c["text"]]
        why = "is older" if source["date"] else "has no date"
        conflicts += [
            {"page": f["page"], "text": f"This source {why} and would have replaced: {f['line']}"}
            for f in stayed
            if not any(c["page"] == f["page"] for c in conflicts)
        ]
        return commit.blank(source) | {
            "summary": one_line(answer.get("summary"), 400),
            "changes": changes,
            "not_taken": [{"page": p, "line": x, "why": " ".join(why)} for (p, x), why in not_taken.items()],
            "left_out": _rows(answer, "left_out"),
            "heard": _rows(answer, "heard"),
            "conflicts": [{**c, "settled": False} for c in conflicts],
            "places": places,
        }

    def _stands(self, written: str) -> bool:
        year, month, number = (int(p) for p in written.split("-"))
        days = checks.numbers(self.text)[0]
        return (year, month, number) in days or (None, month, number) in days


def _rows(answer: dict, key: str, most: int = MAX_LIST) -> list[dict]:
    names = ANSWER["properties"][key]["items"]["properties"]
    rows = answer.get(key)
    rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
    return [{name: one_line(row.get(name), 600) for name in names} for row in rows[:most]]

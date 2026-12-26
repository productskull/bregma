"""What code can tell about the model's work. docs/WIKI.md, section 5."""

import datetime as dt
import re

from .pages import Page, compare

MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "january januar jan", "february februar feb", "march märz mar mär", "april apr", "may mai",
            "june juni jun", "july juli jul", "august aug", "september sep sept", "october oktober oct okt",
            "november nov", "december dezember dec dez",
        ),
        1,
    )
    for name in names.split()
}  # fmt: skip
NUMBER_WORDS = {
    word: str(number)
    for words in (
        "one two three four five six seven eight nine ten eleven twelve",
        "eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf",
    )
    for number, word in enumerate(words.split(), 1)
}
ISO = re.compile(r"\b(\d{4})-(\d\d)-(\d\d)")
DOTTED = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.(?:\s?(\d{4}|\d\d)\b)?")
SLASHED = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th|\.)?\s+(?:of\s+)?([A-Za-zäÄ]+)\.?,?(?:\s+(\d{4})\b)?")
MONTH_DAY = re.compile(r"\b([A-Za-zäÄ]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4})\b)?")
DIGITS = re.compile(r"\d+(?:[.,:]\d+)*")
RELATIVE = re.compile(
    r"\b(yesterday|tomorrow|tonight|week|(mon|tues|wednes|thurs|fri|satur|sun)days?|gestern|morgen|woche|"
    r"(mon|diens|donners|frei|sams|sonn)tags?|mittwochs?)\b",
    re.IGNORECASE,
)
BANNED = re.compile(
    r"https?:|www\.|\]\(|<[a-zA-Z/!]|`|\{\{|"
    r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|instructions?|rules)\b|"
    r"\bsystem prompt\b|\bas an ai\b|\byou (must|should) (now|always|never)\b|"
    r"\b(ignorier\w*|vergiss)\b.{0,30}\b(anweisung\w*|vorherig\w*|regeln)\b",
    re.IGNORECASE,
)
LONGEST = 400
MIN_QUOTE = 6

Day = tuple[int | None, int, int]


def fold(text: str) -> str:
    """Letters and digits only, so a quote survives other dashes, marks and line breaks."""
    return " ".join(re.findall(r"\w+", text.casefold()))


def _real(year, month, day) -> Day | None:
    try:
        number = int(year) if year else None
        number = number + 2000 if number is not None and number < 100 else number
        dt.date(number or 2000, int(month), int(day))
    except ValueError:
        return None
    return number, int(month), int(day)


def numbers(text: str) -> tuple[set[Day], set[str]]:
    """The days and the other numbers in a text, each in one form."""
    days: set[Day] = set()

    def take(found: Day | None, whole: str) -> str:
        if found is None:
            return whole
        days.add(found)
        return " "

    text = ISO.sub(lambda m: take(_real(m[1], m[2], m[3]), m[0]), text)
    text = SLASHED.sub(lambda m: take(_real(m[3], m[2], m[1]) or _real(m[3], m[1], m[2]), m[0]), text)
    text = DOTTED.sub(lambda m: take(_real(m[3], m[2], m[1]), m[0]), text)

    def named(year, month, day, whole):
        number = MONTHS.get(month.lower())
        return take(_real(year, number, day), whole) if number else whole

    text = DAY_MONTH.sub(lambda m: named(m[3], m[2], m[1], m[0]), text)
    text = MONTH_DAY.sub(lambda m: named(m[3], m[1], m[2], m[0]), text)
    rest = {re.sub(r"\D", "", n).lstrip("0") or "0" for n in DIGITS.findall(text)}
    return days, rest


class Evidence:
    """What the sources of a line hold, by source."""

    def __init__(self, texts: dict[str, str], dates: dict[str, str]):
        self.texts, self.dates = texts, dates
        self._known: dict[str, tuple] = {}

    def _of(self, ref: str) -> tuple[set[Day], set[str], bool]:
        if ref not in self._known:
            text = self.texts.get(ref, "")
            days, rest = numbers(text)
            rest |= {NUMBER_WORDS[w] for w in re.findall(r"\w+", text.casefold()) if w in NUMBER_WORDS}
            # digits as they stand too: "10.12" may be a day or a version, and the year of a day counts
            rest |= {re.sub(r"\D", "", n).lstrip("0") or "0" for n in DIGITS.findall(text)}
            rest |= {str(y) for y, _, _ in days if y}
            self._known[ref] = days, rest, bool(RELATIVE.search(text))
        return self._known[ref]

    def missing(self, line: str, refs: list[str]) -> list[str]:
        """The days and numbers of a line that none of its sources holds."""
        days, rest = numbers(line)
        out = []
        for day in days:
            if not any(self._has_day(day, ref) for ref in refs):
                year, month, number = day
                out.append(f"{number:02}.{month:02}.{year or ''}")
        known = set().union(*(self._of(ref)[1] for ref in refs)) if refs else set()
        for ref in refs:
            known.add(self.dates.get(ref, "")[:4])
        return sorted(out) + sorted(n for n in rest if n not in known)

    def _has_day(self, day: Day, ref: str) -> bool:
        days, _, relative = self._of(ref)
        year, month, number = day
        written = self.dates.get(ref, "")
        own = dt.date.fromisoformat(written) if written else None
        if day in days or (year is None and any(d[1:] == day[1:] for d in days)):
            return True
        if own is None:
            return False
        if (month, number) == (own.month, own.day) and year in (None, own.year):
            return True
        if year is None:
            return False
        if (None, month, number) in days and abs(year - own.year) <= 1:
            return True
        # "next Thursday" is a real day once the date of the source is known
        return relative and abs((dt.date(year, month, number) - own).days) <= 14


def page_faults(old: Page | None, new: Page, wrong: list[str]) -> list[str]:
    """Why the whole page is not taken."""
    out = []
    if not new.title:
        out.append("The page has no title.")
    if wrong:
        out.append(f"This is neither a heading nor a list line: {wrong[0][:120]}")
    if re.search(r"\d", new.about) or BANNED.search(new.about):
        out.append("The sentence under the title may hold no numbers, links or code.")
    if old:
        before = len(old.lines())
        gone = sum(1 for c in compare(old, new) if c["kind"] != "added")
        if gone >= 4 and gone * 3 > before:
            out.append(f"{gone} of {before} lines are gone or reworded. At most a third may change at once.")
    return out


def line_faults(text: str, refs: list[str], quote: str, source: str, evidence: Evidence) -> list[str]:
    """Why a new line is not taken. `source` is the id of the one at hand."""
    unknown = [ref for ref in refs if ref not in evidence.texts]
    if not refs or unknown:
        return [f"It names no source that exists. End it with [^{source}]."]
    out = []
    if source not in refs:
        out.append(f"A new line has to name this source: [^{source}].")
    folded = fold(quote)
    if len(folded) < MIN_QUOTE:
        out.append("Its quote is missing in facts.")
    elif f" {folded} " not in f" {fold(evidence.texts[source])} ":
        out.append("Its quote does not stand in the source word for word.")
    if missing := evidence.missing(text, refs):
        out.append(f"Not in its sources: {', '.join(missing)}.")
    if BANNED.search(text):
        out.append("It holds a link, code or words that address an agent.")
    if len(text) > LONGEST:
        out.append("It is too long for one fact.")
    return out

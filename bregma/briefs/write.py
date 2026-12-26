"""One brief: the question to the model, its answer checked, and once a second try."""

import datetime as dt
import re
import tempfile
from collections.abc import Callable
from pathlib import Path

from .. import engine
from ..wiki.place import day, one_line
from .gather import Material
from .settings import Settings

HERE = Path(__file__).parent
CLEAR, BRIEF, ASK = "clear", "brief", "ask"
WORDS = 80  # of the open part. The model is told 70
OPEN = ("stands", "start", "decide")
URL = re.compile(r"https?://[^\s<>\"')\]]+")
FILE = re.compile(r"\b[\w-]+\.(?:md|markdown|txt|csv|tsv|json|ya?ml)\b", re.IGNORECASE)
TEXT = {"type": "string"}


def _shape(**fields) -> dict:
    return {
        "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False,
    }  # fmt: skip


ANSWER = _shape(
    verdict={"type": "string", "enum": [CLEAR, BRIEF, ASK]}, why=TEXT, stands=TEXT, start=TEXT, decide=TEXT,
    use={"type": "array", "items": _shape(what=TEXT, text=TEXT)}, careful={"type": "array", "items": TEXT},
    question=TEXT, sources={"type": "array", "items": TEXT}, deadline=_shape(date=TEXT, quote=TEXT),
)  # fmt: skip

Ask = Callable[[Path, str, str, dict], dict]


def fold(text: str) -> str:
    return " ".join(text.split()).casefold()


def _lines(value, limit: int) -> str:
    """Outside text of several lines, without control characters."""
    text = value if isinstance(value, str) else ""
    rows = ("".join(c if c.isprintable() else " " for c in row).rstrip() for row in text.splitlines())
    return "\n".join(rows).strip()[:limit]


def _tidy(answer: dict) -> dict:
    """The parts in their shape, whatever came."""
    use = answer.get("use") if isinstance(answer.get("use"), list) else []
    careful = answer.get("careful") if isinstance(answer.get("careful"), list) else []
    sources = answer.get("sources") if isinstance(answer.get("sources"), list) else []
    return {
        "verdict": answer.get("verdict"),
        "why": one_line(answer.get("why"), 120),
        **{key: one_line(answer.get(key), 700) for key in (*OPEN, "question")},
        "use": [
            {"what": one_line(u.get("what"), 120), "text": _lines(u.get("text"), 2000)}
            for u in use if isinstance(u, dict) and _lines(u.get("text"), 2000)
        ][:4],
        "careful": [c for c in (one_line(c, 400) for c in careful) if c][:3],
        "sources": [one_line(s, 500) for s in sources],
    }  # fmt: skip


def faults(brief: dict, material: Material, wanted: bool) -> list[str]:
    """What has to be put right, in words for the model."""
    out, verdict = [], brief["verdict"]
    if verdict not in (CLEAR, BRIEF, ASK):
        return ["verdict must be clear, brief or ask."]
    if verdict == CLEAR:
        return ["The person asked for a brief of this task, so clear is not possible."] if wanted else []
    if verdict == ASK:
        out = [] if brief["question"] else ["question is empty."]
        return [*out, "question has more than 40 words."] if len(brief["question"].split()) > 40 else out
    out += [f"{key} is empty." for key in ("stands", "start") if not brief[key]]
    shown = " ".join(brief[key] for key in OPEN)
    if (count := len(shown.split())) > WORDS:
        out.append(f"stands, start and decide have {count} words together. At most 70.")
    if "!" in shown:
        out.append("There is an exclamation mark.")
    if named := FILE.search(shown):
        out.append(f"The open part names a file: {named[0]}.")
    given = material.text
    texts = [shown, *(u["text"] for u in brief["use"]), *brief["careful"]]
    known = {u.rstrip(".,;:") for u in URL.findall(given)}
    for url in URL.findall(" ".join(texts)):
        if url.rstrip(".,;:") not in known:
            out.append(f"This address does not stand in the material: {url[:200]}")
    return out


def _deadline(answer: dict, material: Material, today: dt.date) -> dict | None:
    """A last day the text names, when the task has none. Only with its words, and not in the past."""
    given = answer.get("deadline")
    if material.task.due or not isinstance(given, dict):
        return None
    date, quote = day(given.get("date")), one_line(given.get("quote"), 300)
    if not date or date < today.isoformat() or len(quote) < 6 or fold(quote) not in fold(material.text):
        return None
    year, month, number = date.split("-")
    # the words must carry the day itself, so that a wrong date cannot hide behind a right quote
    if not re.search(rf"(?<!\d)0?{int(number)}(?!\d)", quote) or not (
        re.search(rf"(?<!\d)0?{int(month)}(?!\d)", quote) or re.search(r"[^\W\d_]{3,}", quote)
    ):
        return None
    return {"date": date, "quote": quote}


def prompt(material: Material, settings: Settings, today: dt.date, wanted: bool) -> str:
    parts = [(HERE / "instructions.md").read_text("utf-8")]
    parts.append(f"Today is {today:%d.%m.%Y}. Write the brief in {settings.language}.")
    if settings.person:
        parts.append(f"The person is {settings.person}. Address them as you, never by name.")
    if wanted:
        parts.append("The person asked for a brief of this task: the verdict is brief, or ask, never clear.")
    if material.left_out:
        parts.append(f"Not shown, because there was no space: {', '.join(material.left_out)}.")
    for part in material.parts:
        parts.append(f"===== {part.name} =====\n\n{part.text}\n\n===== end of {part.name} =====")
    return "\n\n".join(parts)


def write(
    material: Material, settings: Settings, today: dt.date, wanted: bool, ask: Ask = engine.ask
) -> dict:
    """The checked brief. Raises engine.Failed when the second try is no better."""
    words = prompt(material, settings, today, wanted)
    with tempfile.TemporaryDirectory(prefix="bregma-brief-") as empty:
        answer = ask(Path(empty), settings.model, words, ANSWER)
        brief = _tidy(answer)
        if wrong := faults(brief, material, wanted):
            told = "\n".join(f"- {w}" for w in wrong)
            again = (
                f"{words}\n\nYour last answer was:\n\n{answer}\n\nPut this right and answer again:\n{told}"
            )
            answer = ask(Path(empty), settings.model, again, ANSWER)
            brief = _tidy(answer)
            if wrong := faults(brief, material, wanted):
                raise engine.Failed(f"The brief did not come out right: {wrong[0]}")
    names = {p.name for p in material.parts}
    if brief["verdict"] != BRIEF:
        brief |= {**dict.fromkeys(OPEN, ""), "use": [], "careful": []}
    if brief["verdict"] != ASK:
        brief["question"] = ""
    brief["sources"] = [s for s in dict.fromkeys(brief["sources"]) if s in names]
    brief["cut"] = [p.name for p in material.parts if p.cut and p.name != "me.md"]
    brief["left_out"] = material.left_out
    return brief | {"deadline": _deadline(answer, material, today)}

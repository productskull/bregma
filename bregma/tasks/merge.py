"""Three versions of a task file made into one: what both had, what is here and what is there.

Works on bytes, field by field. Where both sides changed the same thing it asks, and goes on only
with an answer. Nothing here reads or writes a file.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from .frontmatter import Doc
from .model import display

HERE, THERE, BOTH = "here", "there", "both"


@dataclass
class Question:
    """`here` and `there` are the whole texts; an answer is good only for exactly these."""

    field: str
    here: str
    there: str
    both: bool = False


# (question) -> "here", "there", "both" or None when there is no answer yet
Ask = Callable[[Question], str | None]
# (base, here, there, keep both) -> the text, or None when the changes meet
TextMerge = Callable[[str, str, str, bool], str | None]


@dataclass
class Merged:
    data: bytes | None  # None while a question is open
    side: str | None = None  # whose status it has, when the two differ
    open: list[Question] = field(default_factory=list)


@dataclass
class _Part:
    """A field with the lines that belong to it."""

    lines: list[str]
    value: str


def _parts(doc: Doc) -> dict[str, _Part]:
    starts = {i: key for key, i in doc.keys().items()}
    out: dict[str, _Part] = {}
    key = ""
    for i in range(1, doc.end):
        if i in starts:
            key = starts[i]
        out.setdefault(key, _Part([], "")).lines.append(doc.lines[i])
    for key, i in doc.keys().items():
        part = out[key]
        if doc.nested(i) or len(part.lines) > 1:
            text = "".join(line.rstrip() + "\n" for line in part.lines)
            part.value = text.split(":", 1)[1].strip()
        else:
            part.value = doc.value(i)[0]
    if "" in out:
        out[""].value = "".join(line.rstrip() + "\n" for line in out[""].lines)
    return out


def three(base, here, there) -> str | None:
    """The side to take when at most one of them changed, else None."""
    if here == there or there == base:
        return HERE
    return THERE if here == base else None


def _whole(base: bytes, here: bytes, there: bytes, ask: Ask, text_merge: TextMerge) -> Merged:
    """For a file that is not a readable task."""
    texts = [data.decode("utf-8", "surrogateescape") for data in (base, here, there)]
    text = text_merge(*texts, False)
    if text is not None:
        return Merged(text.encode("utf-8", "surrogateescape"))
    question = Question("file", display(texts[1]), display(texts[2]))
    take = ask(question)
    if take is None:
        return Merged(None, open=[question])
    return Merged(there if take == THERE else here)


def merge(
    base: bytes, here: bytes, there: bytes, names: dict[str, str], ask: Ask, text_merge: TextMerge
) -> Merged:
    """`names` maps the app's fields to the words in the files."""
    docs = [Doc.parse(data) for data in (base, here, there)]
    if any(doc is None or not doc.closed for doc in docs):
        return _whole(base, here, there, ask, text_merge)
    mine = docs[1]
    b, h, t = (_parts(doc) for doc in docs)
    app_name = {word: name for name, word in names.items() if word}
    open_questions: list[Question] = []

    def value(parts: dict, key: str) -> str:
        return parts[key].value if key in parts else ""

    def choose(question: Question) -> str:
        take = ask(question)
        if take is None:
            open_questions.append(question)
        return take or HERE

    def side_of(key: str) -> str:
        was, ours, theirs = value(b, key), value(h, key), value(t, key)
        side = three(was, ours, theirs)
        if side:
            return HERE if ours == theirs and key in h else (THERE if ours == theirs else side)
        return choose(Question(app_name.get(key, display(key)), display(ours), display(theirs)))

    status, completed = names["status"], names["completed"]
    differs = value(h, status) != value(t, status)
    sides = {status: side_of(status)}
    keys = [*h, *(key for key in t if key not in h)]
    for key in keys:
        if key == completed:
            if differs:
                sides[key] = sides[status]
            else:  # finished on both sides: the earlier day
                days = sorted((v, s) for v, s in ((value(h, key), HERE), (value(t, key), THERE)) if v)
                sides[key] = three(value(b, key), value(h, key), value(t, key)) or days[0][1]
        elif key == "":
            sides[key] = three(value(b, key), value(h, key), value(t, key)) or HERE
        elif key != status:
            sides[key] = side_of(key)

    lines: list[str] = []
    for key in keys:
        part = (h if sides[key] == HERE else t).get(key)
        for line in part.lines if part else []:
            lines.append(line.rstrip("\r\n") + mine.eol)

    notes = [doc.note() for doc in docs]
    side = three(*notes)
    note = notes[1] if side == HERE else notes[2]
    if side is None:
        note = text_merge(*notes, False)
        if note is None:
            take = choose(Question("note", display(notes[1]), display(notes[2]), True))
            note = {HERE: notes[1], THERE: notes[2]}.get(take)
            if note is None:
                note = text_merge(*notes, True)
    if open_questions:
        return Merged(None, open=open_questions)

    if lines != mine.lines[1 : mine.end]:
        mine.lines[1 : mine.end] = lines
        mine.end = 1 + len(lines)
    if note != notes[1]:
        mine.set_note(note)
    return Merged(mine.bytes(), sides[status] if differs else None)


def title_of(data: bytes, names: dict[str, str], name: str) -> str:
    """The title for a question about a file."""
    doc = Doc.parse(data)
    at = doc.keys().get(names["title"]) if doc else None
    return (display(doc.value(at)[0]) if at is not None else "") or name.removesuffix(".md")

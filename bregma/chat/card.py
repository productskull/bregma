"""A card: a title, numbers, lists and buttons. All text in it is shown as plain text."""

from dataclasses import dataclass, field

MAIN, PLAIN, DANGER = "main", "plain", "danger"
KINDS = (MAIN, PLAIN, DANGER)


class Wrong(ValueError):
    """A card from outside that cannot be used. The words are for the person."""


@dataclass
class Button:
    id: str  # what the bot that listens gets back
    words: str
    kind: str = PLAIN


@dataclass
class Row:
    text: str
    about: list[str] = field(default_factory=list)  # short facts on the same line
    lines: list[str] = field(default_factory=list)  # more, each on a line of its own
    number: int | None = None
    buttons: list[Button] = field(default_factory=list)


@dataclass
class Section:
    title: str
    rows: list[Row]
    more: int = 0  # how many were left out


@dataclass
class Card:
    title: str
    numbers: list[tuple[str, str]] = field(default_factory=list)  # name and value, side by side
    block: list[str] = field(default_factory=list)  # lines of equal width, for a small table
    sections: list[Section] = field(default_factory=list)
    empty: str = ""  # said when there are no sections
    footer: str = ""
    image: str = ""  # the name of a picture that is sent along


def words(card: Card) -> str:
    """For the terminal."""
    rows = [card.title]
    if card.numbers:
        rows.append(", ".join(f"{name}: {value}" for name, value in card.numbers))
    rows += ["", *card.block] if card.block else []
    for section in card.sections:
        rows += ["", section.title]
        for row in section.rows:
            head = f"{row.number}." if row.number else "-"
            rows.append(f"  {head} {row.text}" + (f" ({', '.join(row.about)})" if row.about else ""))
            rows += [f"     {line}" for line in row.lines]
        if section.more:
            rows.append(f"  and {section.more} more")
    if not card.sections and card.empty:
        rows += ["", card.empty]
    if card.footer:
        rows += ["", card.footer]
    return "\n".join(rows)


# From outside ---------------------------------------------------------------------------------


def _only(data, what: str, *keys: str) -> dict:
    if not isinstance(data, dict):
        raise Wrong(f"{what} must be an object.")
    if unknown := set(data) - set(keys):
        raise Wrong(f"{what} does not take {sorted(unknown)[0][:60]!r}. Possible: {', '.join(keys)}.")
    return data


def _text(data: dict, key: str, what: str, needed: bool = False) -> str:
    value = data.get(key, "")
    if not isinstance(value, str) or (needed and not value.strip()):
        raise Wrong(f"{key} of {what} must be text.")
    return value


def _texts(data: dict, key: str, what: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise Wrong(f"{key} of {what} must be a list of texts.")
    return value


def _count(data: dict, key: str, what: str) -> int:
    value = data.get(key, 0)
    if type(value) is not int or value < 0:
        raise Wrong(f"{key} of {what} must be a whole number.")
    return value


def _list(data: dict, key: str, what: str) -> list:
    value = data.get(key, [])
    if not isinstance(value, list):
        raise Wrong(f"{key} of {what} must be a list.")
    return value


def _button(data) -> Button:
    data = _only(data, "A button", "id", "words", "kind")
    kind = data.get("kind", PLAIN)
    if kind not in KINDS:
        raise Wrong(f"kind of a button must be one of {', '.join(KINDS)}.")
    return Button(_text(data, "id", "a button", True), _text(data, "words", "a button", True), kind)


def _row(data) -> Row:
    data = _only(data, "A row", "text", "about", "lines", "number", "buttons")
    return Row(
        _text(data, "text", "a row", True),
        _texts(data, "about", "a row"),
        _texts(data, "lines", "a row"),
        _count(data, "number", "a row") or None,
        [_button(b) for b in _list(data, "buttons", "a row")],
    )


def _section(data) -> Section:
    data = _only(data, "A section", "title", "rows", "more")
    rows = [_row(r) for r in _list(data, "rows", "a section")]
    return Section(_text(data, "title", "a section"), rows, _count(data, "more", "a section"))


def from_json(data) -> Card:
    """A card made by another program, with the names of the fields above."""
    keys = ("title", "numbers", "block", "sections", "empty", "footer", "image")
    data = _only(data, "A card", *keys)
    numbers = _list(data, "numbers", "a card")
    if not all(isinstance(n, list) and len(n) == 2 and all(isinstance(v, str) for v in n) for n in numbers):
        raise Wrong("numbers of a card must be pairs of texts: a name and a value.")
    return Card(
        _text(data, "title", "a card", True),
        [(name, value) for name, value in numbers],
        _texts(data, "block", "a card"),
        [_section(s) for s in _list(data, "sections", "a card")],
        *(_text(data, key, "a card") for key in ("empty", "footer", "image")),
    )

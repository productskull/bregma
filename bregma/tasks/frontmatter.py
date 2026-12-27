"""The `---` block of a task file, read and changed line by line.

Lines keep their own endings and bytes that are not UTF-8 survive the round trip, so a file that is
written back differs only in the lines that were changed. It is not a YAML parser: hand-written
titles often hold a colon.
"""

import re

BOM = b"\xef\xbb\xbf"
DOUBLE = re.compile(r'"((?:[^"\\]|\\.)*)"(\s+#.*)?')
SINGLE = re.compile(r"'((?:[^']|'')*)'(\s+#.*)?")
COMMENT = re.compile(r"(?:^|\s+)#.*$")
ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|.)")
ESCAPES = {
    "\\": "\\", '"': '"', "/": "/", " ": " ", "n": "\n", "t": "\t", "r": "\r", "0": "\0", "a": "\a",
    "b": "\b", "e": "\x1b", "f": "\f", "v": "\v", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029",
}  # fmt: skip
SPECIAL = "!&*-?:,[]{}#|>'\"%@`"
WORDS = {"true", "false", "yes", "no", "on", "off", "y", "n", "null", "~", "<<", "="}
NUMBER = re.compile(
    r"[-+]?(\d[\d_]*(\.[\d_]*)?([eE][-+]?\d+)?|\.\d+([eE][-+]?\d+)?|0x[0-9a-fA-F_]+|0o?[0-7_]+|0b[01_]+"
    r"|\.(inf|Inf|INF)|\d[\d_]*(:[0-5]?\d)+(\.\d*)?)|\.(nan|NaN|NAN)"
)
ITEM = re.compile(r"\s*-(?:\s+(.*))?")
DATE = re.compile(r"\d{4}-\d\d?-\d\d?([Tt ].*)?")


def _split_lines(text: str) -> list[str]:
    parts = text.split("\n")
    lines = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def _unescape(match: re.Match) -> str:
    code = match[1]
    if len(code) > 1:
        number = int(code[1:], 16)
        return chr(number) if number < 0x110000 and not 0xD800 <= number < 0xE000 else match[0]
    return ESCAPES.get(code, match[0])


def decode(raw: str, typed: bool) -> tuple[str, bool, str]:
    """The value written as `raw`: (value, was quoted, comment after it). `typed` fields hold a
    fixed kind of word, where ` #` starts a comment; in free text it belongs to the text."""
    if match := DOUBLE.fullmatch(raw):
        return ESCAPE.sub(_unescape, match[1]).strip(), True, match[2] or ""
    if match := SINGLE.fullmatch(raw):
        return match[1].replace("''", "'").strip(), True, match[2] or ""
    comment = ""
    if typed and (match := COMMENT.search(raw)):
        raw, comment = raw[: match.start()], match[0]
    return raw, False, comment


def quote(value: str) -> str:
    """`value` as it is written after `key: `, in quotes only where YAML needs them."""
    if not value:
        return ""
    needs = (
        value[0] in SPECIAL
        or value != value.strip()
        or ": " in value
        or value.endswith(":")
        or " #" in value
        or value.lower() in WORDS
        or NUMBER.fullmatch(value)
        or DATE.fullmatch(value)
    )
    if not needs:
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Doc:
    def __init__(self, bom: bytes, lines: list[str]):
        self.bom, self.lines = bom, lines
        self.end = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)

    @classmethod
    def parse(cls, data: bytes) -> "Doc | None":
        """None when the file does not start with a block."""
        bom = BOM if data.startswith(BOM) else b""
        lines = _split_lines(data[len(bom) :].decode("utf-8", "surrogateescape"))
        if not lines or lines[0].rstrip() != "---":
            return None
        return cls(bom, lines)

    def bytes(self) -> bytes:
        return self.bom + "".join(self.lines).encode("utf-8", "surrogateescape")

    @property
    def closed(self) -> bool:
        return self.end is not None

    @property
    def eol(self) -> str:
        return "\r\n" if self.lines[0].endswith("\r\n") else "\n"

    def keys(self) -> dict[str, int]:
        """Each key and the number of the first line that has it. Nothing from an open block."""
        out: dict[str, int] = {}
        for i in range(1, self.end or 0):
            line = self.lines[i].rstrip()
            if line and line[0] not in " \t#-" and ":" in line:
                out.setdefault(line.split(":", 1)[0].strip(), i)
        return out

    def _parts(self, i: int) -> tuple[str, str, str, str]:
        """A key line as (head up to the colon and spaces, value, trailing space, line ending)."""
        line = self.lines[i]
        body = line.rstrip("\r\n")
        head, rest = body.split(":", 1)
        spaces = rest[: len(rest) - len(rest.lstrip(" \t"))]
        value = rest[len(spaces) :].rstrip()
        return f"{head}:{spaces}", value, rest[len(spaces) + len(value) :], line[len(body) :]

    def value(self, i: int, typed: bool = False) -> tuple[str, bool]:
        """(value, was quoted) of the key line `i`."""
        value, quoted, _ = decode(self._parts(i)[1], typed)
        return value, quoted

    def nested(self, i: int) -> bool:
        """True when the value goes on in the lines below: a list or a block of text."""
        raw = self._parts(i)[1]
        if raw.startswith(("|", ">")):
            return True
        if raw and not raw.startswith("#"):
            return False
        for line in self.lines[i + 1 : self.end]:
            if line.strip() and not line.startswith("#"):
                return line.startswith((" ", "\t", "- ")) or line.rstrip() == "-"
        return False

    def items(self, i: int) -> tuple[list[str], int] | None:
        """The plain list below the key line `i`: (values, the line after it). None when there is none,
        or when it holds more than plain words."""
        raw = self._parts(i)[1]
        if raw and not raw.startswith("#"):
            return None
        out, last, comment = [], i + 1, False
        for n in range(i + 1, self.end or 0):
            line = self.lines[n].rstrip()
            if match := ITEM.fullmatch(line):
                value, quoted, _ = decode(match[1] or "", True)
                if comment or (
                    not quoted and (": " in value or value.startswith(("- ", "[", "{", "|", ">")))
                ):
                    return None
                out.append(value)
                last = n + 1
            elif line.lstrip().startswith("#"):
                comment = True
            elif line.startswith((" ", "\t")):
                return None
            elif line:
                break
        return (out, last) if out else None

    def cut(self, start: int, stop: int) -> None:
        """Take lines out of the block."""
        del self.lines[start:stop]
        self.end -= stop - start

    def put(self, key: str, written: str, typed: bool = False) -> None:
        """Set `key` to the already quoted `written`; a new key goes at the end of the block."""
        i = self.keys().get(key)
        if i is None:
            line = f"{key}: {written}" if written else f"{key}:"
            self.lines.insert(self.end, line + self.eol)
            self.end += 1
            return
        head, raw, trail, ending = self._parts(i)
        comment = decode(raw, typed)[2]
        if written:
            if head.endswith(":"):
                head += " "
            if comment and not comment[0].isspace():
                comment = " " + comment
        else:
            head = head.rstrip(" \t")
            if comment and not comment[0].isspace():
                comment = " " + comment
        self.lines[i] = head + written + comment + trail + ending

    # The note --------------------------------------------------------------------------------

    @property
    def start(self) -> int:
        """The first line of the note."""
        return self.end + 1 if self.closed else 1

    def note(self) -> str:
        return "".join(self.lines[self.start :]).replace("\r\n", "\n")

    def _end_line(self) -> None:
        if self.lines and not self.lines[-1].endswith("\n"):
            self.lines[-1] += self.eol

    def set_note(self, note: str) -> None:
        del self.lines[self.start :]
        if note:
            self._end_line()
            text = note.replace("\r\n", "\n").replace("\r", "\n").replace("\n", self.eol)
            self.lines += _split_lines(text)

    def append(self, text: str, gap: bool = False) -> None:
        """Add `text` as new lines at the end. The file ends as it did: with a line end or without.
        `gap` puts an empty line between it and the note that is there."""
        ended = self.lines[-1].endswith("\n")
        self._end_line()
        clean = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        if gap and len(self.lines) > self.start and self.lines[-1].strip():
            self.lines.append(self.eol)
        self.lines += _split_lines(clean.replace("\n", self.eol) + (self.eol if ended else ""))

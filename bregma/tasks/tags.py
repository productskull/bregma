"""The words of a tag: how they are read from a file, checked and written."""

import unicodedata

from .errors import Invalid

LONGEST, MOST = 50, 30
NOT_IN = set(",[]{}\"'#\\")


def tidy(text: str) -> str:
    """One way to write a tag: small letters, no # before it, hyphens for spaces."""
    text = unicodedata.normalize("NFC", text).strip().strip("\"'").strip()
    return "-".join(text.removeprefix("#").lower().split())


def split(text: str) -> list[str]:
    """`a, b` or `[a, b]` as tags, each once."""
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return list(dict.fromkeys(t for t in map(tidy, text.split(",")) if t))


def one(text: str) -> str:
    """A single tag that may be written."""
    tag = tidy(text)
    if not tag or len(tag) > LONGEST or any(c in NOT_IN or not c.isprintable() for c in tag):
        raise Invalid(
            f"A tag is one word of at most {LONGEST} characters, without commas, quotes or brackets."
        )
    return tag


def checked(tags: list[str]) -> list[str]:
    out = list(dict.fromkeys(one(t) for t in tags))
    if len(out) > MOST:
        raise Invalid(f"A task takes at most {MOST} tags.")
    return out


def under(tag: str, wanted: list[str]) -> bool:
    """`groom/calls` is under `groom`, as in Obsidian."""
    return any(tag == w or tag.startswith(f"{w}/") for w in wanted)

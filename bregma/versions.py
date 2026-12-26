"""Version numbers as Bregma uses them: 0.14.0, nothing else."""

import re

_NUMBER = re.compile(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}")


def parts(text) -> tuple[int, ...] | None:
    """(0, 14, 0), or None for anything that does not look like a version."""
    if not isinstance(text, str) or not _NUMBER.fullmatch(text):
        return None
    return tuple(int(part) for part in text.split("."))


def newer(one, other) -> bool:
    """Whether `one` is a later version than `other`. False when either is not a version."""
    a, b = parts(one), parts(other)
    return a is not None and b is not None and a > b

"""Whether two titles are about the same thing, by the words they share."""

import re

_WORDS = """
the and for with from about your der die das den dem des ein eine einen und für mit von vom zum zur
bei bis auf pay send book check reply call sign bezahlen senden prüfen antworten
"""
_COMMON = frozenset(_WORDS.split())


def words(title: str) -> set[str]:
    return {w for w in re.findall(r"\w{3,}", title.casefold()) if w not in _COMMON}


def alike(one: str, other: str) -> bool:
    a, b = words(one), words(other)
    shared = len(a & b)
    return shared >= 2 and shared / min(len(a), len(b)) > 0.5

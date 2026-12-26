"""A date from the model counts only when the mail's own words carry it."""

import datetime as dt
import re

MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "january januar jänner jan",
            "february februar feber feb",
            "march märz maerz mar mär",
            "april apr",
            "may mai",
            "june juni jun",
            "july juli jul",
            "august aug",
            "september sept sep",
            "october oktober oct okt",
            "november nov",
            "december dezember dec dez",
        ),
        1,
    )
    for name in names.split()
}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
# "may" and "mar" are ordinary words, so alone they do not count as a month
_LONE_MONTH = "|".join(sorted(set(MONTHS) - {"may", "mar"}, key=len, reverse=True))

# (pattern, order of the groups). A year is optional where the group may be empty.
FORMS = [
    (r"\b(\d{4})-(\d{2})-(\d{2})\b", "ymd"),
    (r"(?<![\d.])(\d{1,2})\.\s?(\d{1,2})\.((?:\s(?=\d{4}\b))?(?:\d{4}|\d{2})\b)?(?!\d)", "dmy"),
    (rf"\b(\d{{1,2}})(?:\.|st|nd|rd|th)?\s+(?:of\s+)?({_MONTH})\b\.?(?:,?\s+(\d{{4}}))?", "dmy"),
    (rf"\b({_MONTH})\b\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?!\.\d)(?:,?\s+(\d{{4}}))?", "mdy"),
]

RELATIVE = re.compile(
    r"\b(?:today|tonight|tomorrow|weekend|week|month|days?|monday|tuesday|wednesday|thursday|friday|"
    r"saturday|sunday|eod|heute|morgen|übermorgen|wochen?|wochenende|monats?|monatsende|tagen?|"
    r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag|kw\s?\d{1,2}|"
    rf"end of|ende|{_LONE_MONTH})\b",
    re.IGNORECASE,
)
DAY_ONLY = re.compile(r"\b(?:the |am |den |zum )(\d{1,2})(?:st\b|nd\b|rd\b|th\b|\.(?!\d))", re.IGNORECASE)
RELATIVE_DAYS = 60


def written_dates(quote: str) -> list[tuple[int | None, int, int]]:
    """(year or None, month, day) for every date written out in the words."""
    found, taken = [], []
    for pattern, order in FORMS:
        for match in re.finditer(pattern, quote, re.IGNORECASE):
            if any(match.start() < end and start < match.end() for start, end in taken):
                continue
            parts = dict(zip(order, match.groups(), strict=True))
            month = MONTHS.get(parts["m"].casefold()) if not parts["m"].isdigit() else int(parts["m"])
            day, year = int(parts["d"]), int(parts["y"]) if parts["y"] else None
            if month and 1 <= month <= 12 and 1 <= day <= 31:
                taken.append(match.span())
                found.append((year + 2000 if year is not None and year < 100 else year, month, day))
    return found


def _squeeze(text: str) -> str:
    return " ".join(text.split()).casefold()


def check(due: str, quote: str, mail_text: str, mail_day: dt.date) -> tuple[dt.date | None, str]:
    """The date, or None and why it was not taken."""
    if not due.strip():
        return None, ""
    if not quote.strip() or _squeeze(quote) not in _squeeze(mail_text):
        return None, "no date: the quoted words are not in the mail"
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", due.strip()):
            raise ValueError
        day = dt.date.fromisoformat(due.strip())
    except ValueError:
        return None, "no date: not a real date"
    if day < mail_day:
        return None, "no date: it is before the mail"
    if (day - mail_day).days > 731:
        return None, "no date: more than two years ahead"
    written = written_dates(quote)
    if written:
        for year, month, number in written:
            if (day.month, day.day) != (month, number):
                continue
            # without a year the words mean the next time that day comes
            if day.year == year or (year is None and (day - mail_day).days <= 366):
                return day, ""
        return None, "no date: the quoted words say another date"
    close = (day - mail_day).days <= RELATIVE_DAYS
    only = DAY_ONLY.search(quote)
    named = day.day == int(only[1]) if only else bool(RELATIVE.search(quote))
    ok = close and named
    return (day, "") if ok else (None, "no date: the quoted words do not give it")

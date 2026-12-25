"""When a job was last due, from a cron line of five fields. Local time, without a zone."""

import datetime as dt
from dataclasses import dataclass

LIMITS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
MINUTE = dt.timedelta(minutes=1)
LOOK_BACK = 1500  # days, enough for 29 February


def _values(text: str, low: int, high: int) -> frozenset[int]:
    out = set()
    for part in text.split(","):
        span, _, step = part.partition("/")
        if step and (not step.isdecimal() or int(step) < 1):
            raise ValueError(text)
        if span == "*":
            first, last = low, high
        else:
            start, dash, end = span.partition("-")
            if not start.isdecimal() or (dash and not end.isdecimal()):
                raise ValueError(text)
            first = int(start)
            last = int(end) if dash else high if step else first
        if not low <= first <= last <= high:
            raise ValueError(text)
        out.update(range(first, last + 1, int(step or 1)))
    return frozenset(out)


@dataclass(frozen=True)
class Schedule:
    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]  # 0 is Sunday
    either: bool  # cron's rule: with both a day and a weekday named, one of them is enough

    @classmethod
    def parse(cls, text: str) -> "Schedule":
        """Raises ValueError for what is not a cron line."""
        fields = text.split()
        if len(fields) != 5:
            raise ValueError(text)
        sets = [_values(f, *limits) for f, limits in zip(fields, LIMITS, strict=True)]
        sets[4] = frozenset(day % 7 for day in sets[4])
        either = not fields[2].startswith("*") and not fields[4].startswith("*")
        return cls(*sets, either)

    def _on(self, day: dt.date) -> bool:
        if day.month not in self.months:
            return False
        by_day, by_week = day.day in self.days, day.isoweekday() % 7 in self.weekdays
        return by_day or by_week if self.either else by_day and by_week

    def last(self, now: dt.datetime) -> dt.datetime | None:
        """The latest time at or before `now`."""
        times = [dt.time(h, m) for h in sorted(self.hours) for m in sorted(self.minutes)][::-1]
        for back in range(LOOK_BACK):
            day = now.date() - dt.timedelta(days=back)
            if self._on(day):
                for time in times:
                    if (due := dt.datetime.combine(day, time)) <= now:
                        return due
        return None

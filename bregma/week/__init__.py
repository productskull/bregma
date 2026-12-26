"""The outcomes of the week: a file in the notes, shown on Home. See docs/WEEK.md."""


class WeekError(Exception):
    """Something that cannot be done. The words are for the person."""


class Changed(WeekError):
    """The file is no longer what the person saw."""

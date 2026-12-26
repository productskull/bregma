"""Sources in, pages kept up to date by a run in the background. See docs/WIKI.md."""


class WikiError(Exception):
    """Something that cannot be done. The words are for the person."""


class Stop(WikiError):
    """The whole run ends here, for example without a sign-in. Nothing is lost."""


class Failed(WikiError):
    """This one source could not be processed. It stays in the inbox."""


class Missing(WikiError):
    """Nothing here by that name."""


class Changed(WikiError):
    """It is no longer what the person saw."""

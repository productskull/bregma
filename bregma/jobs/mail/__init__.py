"""Mail to tasks: reads fetched mails and adds untriaged tasks. See docs/MAIL.md."""


class Stop(Exception):
    """Nothing can be done. The words are for the person."""

"""The colours of the workspace for things outside the web page: cards and charts."""


def colours(settings) -> dict[str, str]:
    """Every colour token of the theme. Chats are read dark more often, so `system` means dark."""
    return settings.theme.tokens("light" if settings.theme.mode == "light" else "dark")

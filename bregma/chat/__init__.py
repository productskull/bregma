"""Cards for chats, in one place. Whoever wants to post something builds a `Card`, which knows nothing
of any chat. `render` gives it the look of the workspace and the form of Discord or Slack."""

from . import discord, settings, slack
from .card import Button, Card, Row, Section, Wrong, flat, from_json
from .look import colours

CHATS = {"discord": discord.payload, "slack": slack.payload}


def render(chat: str, card: Card, workspace, buttons: bool = False) -> dict:
    """What `chat` gets for this card. `workspace` is what `workspace.load(root)` gives."""
    return CHATS[chat](flat(card), colours(workspace), buttons)


__all__ = ["CHATS", "Button", "Card", "Row", "Section", "Wrong", "colours", "from_json", "render", "settings"]

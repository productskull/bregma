"""The `summary` part of `.bregma/workspace.json`: which chat, and where its token comes from."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from .. import store

CHATS = ("discord", "slack")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,99}")


class Stop(Exception):
    """The summary cannot be sent. The words are for the person."""


@dataclass
class Chat:
    kind: str
    channel: str = ""  # Discord only; a Slack address belongs to one channel
    env: str = ""
    command: list[str] = field(default_factory=list)
    buttons: bool = False


def load(root: Path) -> Chat:
    data, damaged = store.read_settings(root)
    if damaged:
        raise Stop(damaged)
    given = data.get("summary")
    if not isinstance(given, dict) or not given:
        raise Stop(f"No chat is set up. Add summary to {store.NAMED}.")
    if given.get("to") not in CHATS:
        raise Stop(f"summary.to must be one of {', '.join(CHATS)}.")
    if "token" in given:
        raise Stop(
            "A token does not belong in the settings, because they travel with the workspace. "
            "Use token_env or token_command."
        )
    chat = Chat(given["to"], buttons=given.get("buttons") is True)
    if chat.kind == "discord":
        channel = given.get("channel")
        if not isinstance(channel, str) or not re.fullmatch(r"\d{5,25}", channel):
            raise Stop("summary.channel must be the number of the Discord channel, in quotes.")
        chat.channel = channel
    env, command = given.get("token_env"), given.get("token_command")
    if (env is None) == (command is None):
        raise Stop("summary needs one of token_env and token_command.")
    if env is not None:
        if not isinstance(env, str) or not NAME.fullmatch(env):
            raise Stop("summary.token_env must be the name of a variable.")
        chat.env = env
    else:
        words = isinstance(command, list) and all(isinstance(w, str) and "\0" not in w for w in command)
        if not words or not command or not command[0]:
            raise Stop("summary.token_command must be a list of words.")
        chat.command = command
    return chat

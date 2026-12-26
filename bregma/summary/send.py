"""Sending the summary. Only `bregma summary --send` gets here, never the server, and only these two
addresses are ever used."""

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from .. import secret
from . import discord, slack
from .message import Message
from .settings import Chat, Stop

DISCORD = "https://discord.com/api/v10/channels/{channel}/messages"
SLACK = re.compile(re.escape("https://hooks.slack.com/services/") + r"[A-Za-z0-9/]+")
SECONDS = 20
PAYLOADS = {"discord": discord.payload, "slack": slack.payload}


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(chat: Chat, message: Message, token: str) -> urllib.request.Request:
    head = {"Content-Type": "application/json", "User-Agent": "Bregma"}
    if chat.kind == "discord":
        head["User-Agent"] = "DiscordBot (Bregma, 1.0)"  # the form Discord asks for
        address = DISCORD.format(channel=chat.channel)
        head["Authorization"] = f"Bot {token}"
    else:
        if not SLACK.fullmatch(token):
            raise Stop("The Slack token must be the address of an incoming webhook.")
        address = token
    data = json.dumps(PAYLOADS[chat.kind](message, chat.buttons)).encode()
    return urllib.request.Request(address, data=data, headers=head, method="POST")


def send(root: Path, chat: Chat, message: Message) -> None:
    try:
        token = secret.get("token", chat.env, chat.command, root)
    except secret.NoSecret as err:
        raise Stop(str(err)) from None
    ask = request(chat, message, token)
    name = chat.kind.capitalize()
    try:
        with urllib.request.build_opener(_Stay).open(ask, timeout=SECONDS):
            pass
    except urllib.error.HTTPError as err:
        why = {401: " The token is not accepted.", 403: " It may not write there.", 404: " No such channel."}
        raise Stop(f"{name} refused the message ({err.code}).{why.get(err.code, '')}") from None
    except (OSError, ValueError):  # the address of a webhook is a secret, so it is not repeated
        raise Stop(f"{name} could not be reached.") from None

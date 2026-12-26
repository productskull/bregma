"""Sending a card. Only a command with `--send` gets here, never the server, and only these two addresses
are ever used."""

import json
import re
import secrets
import urllib.error
import urllib.request
from pathlib import Path

from .. import secret, workspace
from . import Card, render
from .settings import Chat, Stop

DISCORD = "https://discord.com/api/v10/channels/{channel}/messages"
SLACK = re.compile(re.escape("https://hooks.slack.com/services/") + r"[A-Za-z0-9/]+")
SECONDS = 20


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


PICTURE = "card.png"


def request(
    root: Path, chat: Chat, card: Card, token: str, picture: bytes | None = None
) -> urllib.request.Request:
    head = {"Content-Type": "application/json", "User-Agent": "Bregma"}
    if chat.kind == "discord":
        head["User-Agent"] = "DiscordBot (Bregma, 1.0)"  # the form Discord asks for
        address = DISCORD.format(channel=chat.channel)
        head["Authorization"] = f"Bot {token}"
    else:
        if not SLACK.fullmatch(token):
            raise Stop("The Slack token must be the address of an incoming webhook.")
        address = token
    if picture is not None:
        if chat.kind != "discord":
            raise Stop("A webhook of Slack cannot bring a picture along.")
        card = Card(title=card.title, image=PICTURE)  # all else is in the picture
    data = json.dumps(render(chat.kind, card, workspace.load(root), chat.buttons)).encode()
    if picture is not None:
        head["Content-Type"], data = _parts(data, picture)
    return urllib.request.Request(address, data=data, headers=head, method="POST")


def _parts(message: bytes, picture: bytes) -> tuple[str, bytes]:
    """The message and its picture as one form."""
    line = secrets.token_hex(16)
    parts = (
        (b'name="payload_json"\r\nContent-Type: application/json', message),
        (f'name="files[0]"; filename="{PICTURE}"\r\nContent-Type: image/png'.encode(), picture),
    )
    body = b"".join(
        b"--%b\r\nContent-Disposition: form-data; %b\r\n\r\n%b\r\n" % (line.encode(), head, data)
        for head, data in parts
    )
    return f"multipart/form-data; boundary={line}", body + b"--%b--\r\n" % line.encode()


def send(root: Path, chat: Chat, card: Card, picture: bytes | None = None) -> None:
    try:
        token = secret.get("token", chat.env, chat.command, root)
    except secret.NoSecret as err:
        raise Stop(str(err)) from None
    ask = request(root, chat, card, token, picture)
    name = chat.kind.capitalize()
    try:
        with urllib.request.build_opener(_Stay).open(ask, timeout=SECONDS):
            pass
    except urllib.error.HTTPError as err:
        why = {401: " The token is not accepted.", 403: " It may not write there.", 404: " No such channel."}
        raise Stop(f"{name} refused the message ({err.code}).{why.get(err.code, '')}") from None
    except (OSError, ValueError):  # the address of a webhook is a secret, so it is not repeated
        raise Stop(f"{name} could not be reached.") from None

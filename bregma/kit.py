"""A page that needs nothing from elsewhere: the styles, fonts, colours and the kit of the UI in one text.

The page of a tool and the still image of a card are made from it, so both look like the app.
"""

import base64
import html
import re
from dataclasses import replace
from pathlib import Path

WEB = Path(__file__).resolve().parent / "web"
FONT = re.compile(r"url\([\"']?/fonts/([\w.-]+)[\"']?\)")
# nothing is loaded and nothing is reached, not even this computer
CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
    "font-src data:; form-action 'none'; base-uri 'none'"
)


class NoKit(Exception):
    """The interface is not built. The words are for the person."""


def _font(web: Path, name: str) -> str:
    data = base64.b64encode((web / "fonts" / name).read_bytes()).decode()
    return f"url(data:font/woff2;base64,{data})"


def document(settings, title: str, body: str, *, mode: str | None = None, web: Path = WEB) -> str:
    """`body` is taken as it is. `settings` is what `workspace.load` gives."""
    try:
        css = (web / "kit" / "kit.css").read_text("utf-8")
        script = (web / "kit" / "kit.js").read_text("utf-8")
        css = FONT.sub(lambda m: _font(web, m[1]), css)
    except OSError:
        raise NoKit("The interface is not built. Run bregma open once.") from None
    # the zoom of the app already counts for a frame inside it
    look = replace(settings.theme, zoom=100, mode=mode or settings.theme.mode)
    return (
        f'<!doctype html>\n<html data-density="{html.escape(look.density)}">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n<style>{css}\n{look.css()}</style>\n"
        f"<script>{_inline(script)}</script>\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )


def _inline(script: str) -> str:
    """A script that cannot end its own element."""
    return re.sub(r"</(?=script)", r"<\\/", script, flags=re.IGNORECASE).replace("<!--", "<\\!--")

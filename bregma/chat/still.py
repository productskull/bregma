"""A still image of a card, for a place that cannot show the live one. The same component draws both; a
browser that is on this computer takes the picture, without a window, a profile or the network."""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .. import kit

WIDE, SECONDS = 520, 40
NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")
APPS = (
    "Google Chrome.app/Contents/MacOS/Google Chrome",
    "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "Chromium.app/Contents/MacOS/Chromium",
    "Brave Browser.app/Contents/MacOS/Brave Browser",
)


class NoStill(Exception):
    """No picture could be made. The words are for the person."""


def browser() -> str:
    for name in NAMES:
        if path := shutil.which(name):
            return path
    for folder in (Path("/Applications"), Path.home() / "Applications"):
        for app in APPS:
            if (folder / app).is_file():
                return str(folder / app)
    raise NoStill("A still image needs Chrome, Edge, Brave or Chromium on this computer.")


def page(card: dict, settings) -> str:
    data = json.dumps(card, ensure_ascii=False).replace("<", "\\u003c")
    body = (
        f'<div id="still"></div>\n<script type="application/json" id="still-card">{data}</script>\n'
        "<script>addEventListener('load', () => document.fonts.ready.then(() => setTimeout(() => {"
        "const box = document.getElementById('still').getBoundingClientRect();"
        "document.title = 'tall ' + Math.ceil(box.height)"
        "}, 50)))</script>"
    )
    mode = "light" if settings.theme.mode == "light" else "dark"  # as with the colours of a chat
    text = kit.document(settings, "Card", body, mode=mode)
    policy = f'<meta http-equiv="Content-Security-Policy" content="{kit.CSP}">'
    return text.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n{policy}', 1)


def make(card: dict, settings) -> bytes:
    """The card as a PNG, twice as fine as it is large."""
    program = browser()
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        (folder / "card.html").write_text(page(card, settings), "utf-8")
        address = (folder / "card.html").as_uri()

        def run(*words: str) -> str:
            command = [
                program, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-sync", "--hide-scrollbars",
                "--virtual-time-budget=3000", "--force-device-scale-factor=2",
                f"--user-data-dir={folder / 'profile'}", *words, address,
            ]  # fmt: skip
            env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "TMPDIR", "USER") if k in os.environ}
            try:
                done = subprocess.run(
                    command,
                    cwd=folder,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=SECONDS,
                )
            except (OSError, subprocess.TimeoutExpired):
                raise NoStill("The browser did not take the picture.") from None
            return done.stdout.decode("utf-8", "replace")

        tall = re.search(r"<title>tall (\d{1,5})</title>", run(f"--window-size={WIDE},800", "--dump-dom"))
        if not tall:
            raise NoStill("The browser could not draw the card.")
        run(f"--window-size={WIDE},{min(4000, int(tall[1]))}", f"--screenshot={folder / 'card.png'}")
        try:
            return (folder / "card.png").read_bytes()
        except OSError:
            raise NoStill("The browser did not take the picture.") from None

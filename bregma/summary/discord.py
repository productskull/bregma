"""The summary as a Discord message: one embed, and a row of buttons for each numbered task.

A button's id is `task:<action>:<file name without .md>`. A bot that listens for these does the work
with `bregma task`, and shows the message again with `bregma summary --payload discord`.
"""

import re

from .message import CHOSEN, CRITICAL, DUE, OVERDUE, Message

COLOURS = {"critical": 0xD64545, "warn": 0xE0A030, "plain": 0x4A7FC1, "fine": 0x3E9B63}
KINDS = {CRITICAL: "🔴", OVERDUE: "⏰", DUE: "📅", CHOSEN: "🔹"}
MARKS = {"good": "✓", "grew": "✗", "quiet": "·", "ahead": " "}
BUTTONS = {"done": ("Done", 3), "start": ("Start", 2), "tomorrow": ("Tomorrow", 2)}
TEXT = 4096  # what Discord takes in a description
ID = 100
SPECIAL = re.compile(r"([\\*_~`|>\[\]()#<@])")


def plain(text: str) -> str:
    """Outside text: no formatting, links or mentions."""
    return SPECIAL.sub(r"\\\1", "".join(c if c.isprintable() else " " for c in text))


def _week(message: Message) -> str:
    if not message.week:
        return ""
    marks = "".join(f"{MARKS[d['how']]}  " for d in message.week).rstrip()
    return f"```\nMo Tu We Th Fr Sa Su\n{marks}\n```"


def _body(message: Message) -> str:
    out = f"{', '.join(message.facts)}\n{_week(message)}".rstrip()
    for section in message.sections:
        block = [f"\n\n**{section.title}**"]
        left = section.more
        for i, line in enumerate(section.lines):
            head = f"**{line.number}** " if line.number else ""
            title = line.title if len(line.title) <= 90 else f"{line.title[:87]}..."
            about = f" · {plain(', '.join(line.about))}" if line.about else ""
            row = f"{head}{KINDS[line.kind]} {plain(title)}{about}"
            if len(out) + sum(len(b) + 1 for b in block) + len(row) > TEXT - 60:
                left += len(section.lines) - i
                break
            block.append(row)
        if len(block) == 1:
            break
        if left:
            block.append(f"and {left} more")
        out += "\n".join(block)
    return out if message.sections else f"{out}\n\nNothing is due."


def _buttons(message: Message) -> list[dict]:
    rows = []
    for line in (line for section in message.sections for line in section.lines if line.number):
        stem = line.task.removesuffix(".md")
        made = []
        for action in line.can:
            words, style = BUTTONS[action]
            key = f"task:{action}:{stem}"
            if ":" not in stem and len(key) <= ID:
                made.append({"type": 2, "style": style, "label": f"{line.number} {words}", "custom_id": key})
        if made:
            rows.append({"type": 1, "components": made})
    return rows[:5]


def payload(message: Message, buttons: bool = False) -> dict:
    embed = {
        "title": plain(message.title)[:256],
        "description": _body(message),
        "color": COLOURS[message.tone],
    }
    if message.footer:
        embed["footer"] = {"text": message.footer}
    return {
        "embeds": [embed],
        "components": _buttons(message) if buttons else [],
        "allowed_mentions": {"parse": []},
    }

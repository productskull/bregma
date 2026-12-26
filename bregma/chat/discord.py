"""A card as a Discord message, in the accent colour of the workspace: title, numbers and picture in one
embed, the lists in a second one right above their buttons."""

import re

from .card import DANGER, MAIN, PLAIN, Card, Row

STYLES = {MAIN: 3, PLAIN: 2, DANGER: 4}
TEXT = 4096  # what Discord takes in a description
ALL = 5500  # and in all embeds of a message, with some room
NUMBERS, ROWS, IN_ROW, ID, LABEL = 25, 5, 5, 100, 80
SPECIAL = re.compile(r"([\\*_~`|>\[\]()#<@])")


def plain(text: str) -> str:
    """Outside text: no formatting, links or mentions."""
    return SPECIAL.sub(r"\\\1", "".join(c if c.isprintable() else " " for c in text))


def _short(text: str, most: int) -> str:
    return text if len(text) <= most else f"{text[: most - 3]}..."


def _row(row: Row) -> str:
    head = f"**{row.number}**  " if row.number else ""
    about = f"  ·  {plain(_short(', '.join(row.about), 200))}" if row.about else ""
    out = f"{head}{plain(_short(row.text, 90))}{about}"
    return "\n".join([out, *(f"-# {plain(_short(line, 150))}" for line in row.lines)])


def _lists(card: Card, room: int) -> str:
    out = ""
    for section in card.sections:
        block, left = [f"**{plain(section.title)}**"] if section.title else [], section.more
        heads = len(block)
        for i, row in enumerate(section.rows):
            text = _row(row)
            if len(out) + sum(len(b) + 1 for b in block) + len(text) > room - 60:
                left += len(section.rows) - i
                break
            block.append(text)
        if len(block) == heads:
            break
        if left:
            block.append(f"and {left} more")
        out += ("\n\n" if out else "") + "\n".join(block)
    return out or plain(card.empty)


def _buttons(card: Card) -> list[dict]:
    rows = []
    for row in (row for section in card.sections for row in section.rows):
        head = f"{row.number} " if row.number else ""
        made = [
            {
                "type": 2,
                "style": STYLES[button.kind],
                "label": f"{head}{button.words}"[:LABEL],
                "custom_id": button.id,
            }
            for button in row.buttons
            if len(button.id) <= ID
        ]
        if made:
            rows.append({"type": 1, "components": made[:IN_ROW]})
    return rows[:ROWS]


def payload(card: Card, colours: dict, buttons: bool = False) -> dict:
    colour = int(colours["accent"][1:], 16)
    top = {"title": plain(card.title)[:256], "color": colour}
    if card.numbers:
        top["fields"] = [
            {"name": name[:256], "value": plain(value)[:1024] or "-", "inline": True}
            for name, value in card.numbers[:NUMBERS]
        ]
    if card.block:
        table = "\n".join(line.replace("`", "'") for line in card.block)
        top["description"] = f"```\n{table[:1500]}\n```"
    if card.image:
        top["image"] = {"url": f"attachment://{card.image}"}
    used = len(top["title"]) + len(top.get("description", ""))
    used += sum(len(f["name"]) + len(f["value"]) for f in top.get("fields", []))
    embeds = [top]
    if lists := _lists(card, min(TEXT, ALL - used)):
        embeds.append({"color": colour, "description": lists})
    if card.footer:
        embeds[-1]["footer"] = {"text": card.footer[:500]}
    return {
        "embeds": embeds,
        "components": _buttons(card) if buttons else [],
        "allowed_mentions": {"parse": []},
    }

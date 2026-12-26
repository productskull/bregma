"""The summary as a Slack message in blocks. Without buttons, which would need an app of one's own."""

from .message import CHOSEN, CRITICAL, DUE, OVERDUE, Message

KINDS = {
    CRITICAL: ":red_circle:",
    OVERDUE: ":alarm_clock:",
    DUE: ":calendar:",
    CHOSEN: ":small_blue_diamond:",
}
MARKS = {"good": "✓", "grew": "✗", "quiet": "·", "ahead": " "}
TEXT = 3000  # what Slack takes in one block


def plain(text: str) -> str:
    """Outside text: no links or mentions, and the signs that format become harmless."""
    text = "".join(c if c.isprintable() else " " for c in text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "".join(f"{c}\u200b" if c in "*_~`" else c for c in text)


def _block(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def payload(message: Message, buttons: bool = False) -> dict:
    title = "".join(c if c.isprintable() else " " for c in message.title)[:150]
    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": title, "emoji": False}},
        _block(plain(", ".join(message.facts))),
    ]
    if message.week:
        marks = "".join(f"{MARKS[d['how']]}  " for d in message.week).rstrip()
        blocks.append(_block(f"```Mo Tu We Th Fr Sa Su\n{marks}```"))
    for section in message.sections:
        out, left = f"*{section.title}*", section.more
        for i, line in enumerate(section.lines):
            head = f"{line.number}. " if line.number else ""
            words = line.title if len(line.title) <= 150 else f"{line.title[:147]}..."
            about = f" · {plain(', '.join(line.about))}" if line.about else ""
            row = f"\n{head}{KINDS[line.kind]} {plain(words)}{about}"
            if len(out) + len(row) > TEXT - 40:
                left += len(section.lines) - i
                break
            out += row
        blocks.append(_block(out + (f"\nand {left} more" if left else "")))
    if not message.sections:
        blocks.append(_block("Nothing is due."))
    if message.footer:
        blocks.append({"type": "context", "elements": [{"type": "plain_text", "text": message.footer}]})
    return {"text": title, "blocks": blocks, "unfurl_links": False, "unfurl_media": False}

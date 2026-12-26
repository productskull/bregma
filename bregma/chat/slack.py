"""A card as a Slack message in blocks. Without buttons and colour, which would need an app of one's own,
and without a picture, which a webhook cannot bring along."""

from .card import Card

TEXT = 3000  # what Slack takes in one block


def plain(text: str) -> str:
    """Outside text: no links or mentions, and the signs that format become harmless."""
    text = "".join(c if c.isprintable() else " " for c in text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "".join(f"{c}\u200b" if c in "*_~`" else c for c in text)


def _block(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text[:TEXT]}}


def payload(card: Card, colours: dict, buttons: bool = False) -> dict:
    title = "".join(c if c.isprintable() else " " for c in card.title)[:150]
    blocks = [{"type": "header", "text": {"type": "plain_text", "text": title, "emoji": False}}]
    if card.numbers:
        blocks.append(_block(plain(", ".join(f"{name}: {value}" for name, value in card.numbers))))
    if card.block:
        table = "\n".join(line.replace("`", "'") for line in card.block)
        blocks.append(_block(f"```{table[:1500]}```"))
    for section in card.sections[:40]:
        out, left = f"*{plain(section.title)}*" if section.title else "", section.more
        for i, row in enumerate(section.rows):
            head = f"{row.number}. " if row.number else ""
            words = row.text if len(row.text) <= 150 else f"{row.text[:147]}..."
            about = f" · {plain(', '.join(row.about))}" if row.about else ""
            text = "\n".join([f"\n{head}{plain(words)}{about}", *(f"    {plain(x)}" for x in row.lines)])
            if len(out) + len(text) > TEXT - 40:
                left += len(section.rows) - i
                break
            out += text
        blocks.append(_block(out + (f"\nand {left} more" if left else "")))
    if not card.sections and card.empty:
        blocks.append(_block(plain(card.empty)))
    if card.footer:
        footer = {"type": "plain_text", "text": card.footer[:500]}
        blocks.append({"type": "context", "elements": [footer]})
    return {"text": title, "blocks": blocks, "unfurl_links": False, "unfurl_media": False}

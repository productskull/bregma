"""report.md of a replay: the numbers, then one table for each outcome."""

from .pipeline import Result
from .source import Mail

ORDER = ("task", "news", "same", "info", "none", "left_out", "failed")
HEAD = ("Date", "Sender", "Subject", "Title", "Due, with the words", "Matched task", "Reason")


def escape(text: str) -> str:
    text = " ".join(str(text).split())
    for char in "\\`*_[]<>|#~&!":
        text = text.replace(char, f"\\{char}")
    return text.replace("://", ":\\//")


def _row(mail: Mail, result: Result) -> str:
    due = f"{result.due} ({result.due_quote})" if result.due else ""
    matched = result.task if result.outcome in ("news", "same") else ""
    reason = f"{result.kind}: {result.reason}" if result.kind else result.reason
    cells = (f"{mail.day:%d.%m.%Y}", mail.sender, mail.subject, result.title, due, matched, reason)
    return "| " + " | ".join(escape(c) for c in cells) + " |"


def write(records: list[tuple[Mail, Result]], out: dict, prices: dict | None, bad: int = 0) -> str:
    tokens = out["tokens"]
    lines = ["# Mail replay", "", f"Model: {escape(out['model'])}", "", f"Mails: {len(records)}", ""]
    for outcome in ORDER:
        lines.append(f"- {outcome}: {sum(r.outcome == outcome for _, r in records)}")
    if bad:
        lines.append(f"- files that could not be read: {bad}")
    lines += ["", f"Tokens: {tokens['in']} in, {tokens['out']} out"]
    if prices:
        cost = (tokens["in"] * prices["in"] + tokens["out"] * prices["out"]) / 1_000_000
        lines += ["", f"Estimated cost: {cost:.4f} (from the prices in the settings)"]
    for outcome in ORDER:
        rows = [_row(m, r) for m, r in records if r.outcome == outcome]
        if rows:
            lines += ["", f"## {outcome} ({len(rows)})", ""]
            lines += ["| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD), *rows]
    return "\n".join(lines) + "\n"

"""Lines that rest only on earlier versions of a document, after a new version was read."""

from . import checks, feed


def find(work) -> list[dict]:
    """A line whose quote still stands gets the new id. The others are what the person is asked about."""
    if not work.versions:
        return []
    quotes: dict[tuple, list[str]] = {}
    kept = set()
    for entry in feed.every(work.place):  # newest first
        if entry["source"]["id"] not in work.versions:
            continue
        for change in entry["changes"]:
            if checks.fold(change["quote"]):
                quotes.setdefault((change["page"], change["new"]), []).append(change["quote"])
        kept |= {(g["page"], g["line"]) for g in entry.get("gone", []) if g["state"] == "kept"}
    text, out = f" {checks.fold(work.text)} ", []
    for name in sorted({*work.old, *work.pages}):
        page = work.pages.get(name) or work.old[name]
        for _, line in page.lines():
            if not line.refs or not set(line.refs) <= work.versions:
                continue
            said = quotes.get((name, line.text), [])
            if any(f" {checks.fold(quote)} " in text for quote in said):
                line.refs = [*line.refs, work.source["id"]]
                work.pages[name] = page  # written, but no change in the feed
            elif (name, line.text) not in kept:
                out.append(
                    {"page": name, "line": line.text, "quote": said[0] if said else "", "state": "open"}
                )
    return out

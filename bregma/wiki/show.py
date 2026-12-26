"""The wiki as the page asks for it. Reading only."""

from . import Missing, feed, sources
from .pages import NAME, Page, as_of
from .place import Place


def state(place: Place) -> dict:
    entries = feed.every(place)
    failed = {e["source"]["name"] for e in entries if e["state"] == "failed"}
    waiting = [{"name": i.name, "failed": i.name in failed} for i in sources.waiting(place)]
    told, running = place.progress(), None
    if place.is_running():
        first = next((w["name"] for w in waiting if not w["failed"]), "")
        running = told.get("running") or {"name": first, "done": 0, "total": 0, "since": told.get("last")}
    return {
        "folder": {"path": place.wiki_path, "exists": place.exists},
        "waiting": waiting,
        "running": running,
        "problem": told.get("problem"),
        "last": told.get("last"),
        "needs": sum(feed.needs(e) for e in entries),
        "pages": len(feed.page_files(place)),
    }


def pages(place: Place, words: str = "") -> list[dict]:
    known, wanted = sources.known(place), words.casefold().split()
    out = []
    for path, page in sorted(feed.load(place).items()):
        lines = [line.text for _, line in page.lines()]
        text = " ".join([page.title, page.about, *lines]).casefold()
        if not all(word in text for word in wanted):
            continue
        hits = [x for x in lines if any(word in x.casefold() for word in wanted)]
        hits.sort(key=lambda x: -sum(word in x.casefold() for word in wanted))
        out.append({**_head(path, page, known), "lines": len(lines), "hits": hits[:5]})
    return out


def _head(path: str, page: Page, known: dict) -> dict:
    return {"path": path, "title": page.title, "about": page.about, "as_of": as_of(page, known)}


def page(place: Place, path: str) -> dict:
    found = feed.load(place).get(path) if NAME.fullmatch(path) else None
    if found is None:
        raise Missing("There is no page at this address.")
    known = sources.known(place)
    sections, used = [], {}
    for title, lines in found.sections:
        if not lines:
            continue
        rows = []
        for line in lines:
            refs = [r for r in line.refs if r in known]
            used |= {r: public(known[r]) for r in refs}
            rows.append({"text": f"{line.text} {line.tail}".strip(), "sources": refs})
        sections.append({"title": title, "lines": rows})
    return {**_head(path, found, known), "sections": sections, "sources": used}


def public(one: dict) -> dict:
    return {key: one[key] for key in ("id", "title", "date", "from", "link", "kind")}


def source(place: Place, source_id: str) -> dict:
    one = sources.known(place).get(source_id)
    if one is None:
        raise Missing("There is no such source.")
    return {"source": public(one), "folder": one["folder"], "text": sources.text_of(place, one)}

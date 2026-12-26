"""Writing the result of one source so that a run killed in between can be finished by the next."""

import json
import shutil
from pathlib import Path

from .. import store
from . import Changed, feed, sources
from .pages import Page, compare, parse, render
from .place import Place, now, sha

PLAN = "plan.json"


def make(
    place: Place, *, entry: dict, pages: dict[str, Page | None], expect: dict[str, str], source: dict,
    files: dict[str, bytes], known: dict[str, dict], item: sources.Item | None,
) -> None:  # fmt: skip
    """Puts everything beside the workspace first, then writes it there."""
    folder = place.state / "wiki-commit"
    shutil.rmtree(folder, ignore_errors=True)
    where = sources.folder_for(place, source["received"], source["title"], source["id"])
    known = known | {source["id"]: sources.with_place(source, where)}
    wiki = place.wiki.relative_to(place.root)
    for name, data in files.items():
        place.write(folder / "files" / name, data)
    texts = {n: None if p is None or p.empty() else render(p, n, known, wiki) for n, p in pages.items()}
    plan = {
        "entry": entry, "pages": texts, "expect": {n: expect.get(n) for n in pages}, "source": source,
        "folder": where, "files": list(files),
        "item": {"path": str(item.path), "kind": item.kind, "id": item.id} if item else None,
    }  # fmt: skip
    place.write_json(folder / PLAN, plan)
    _apply(place, folder, plan, again=False)


def finish(place: Place) -> None:
    """What a killed run had ready but not all written."""
    folder = place.state / "wiki-commit"
    try:
        plan = json.loads((folder / PLAN).read_bytes())
    except (OSError, ValueError):
        shutil.rmtree(folder, ignore_errors=True)
        return
    _apply(place, folder, plan, again=True)


def _apply(place: Place, folder: Path, plan: dict, again: bool) -> None:
    with store.lock(place.root):
        here = feed.digest(feed.page_files(place))
        for name, text in list(plan["pages"].items()):
            target = sha(text.encode()) if text is not None else None
            if here.get(name) not in (plan["expect"][name], target):
                if not again:
                    shutil.rmtree(folder, ignore_errors=True)
                    raise Changed("A page was changed while this source was being read.")
                del plan["pages"][name]  # the person's version stays
        kept = place.root / plan["folder"]
        for name in plan["files"]:
            place.write(kept / name, (folder / "files" / name).read_bytes())
        place.write_json(kept / "source.json", plan["source"])
        for name, text in plan["pages"].items():
            feed.write_page(place, name, text)
        feed.write_index(place)
        feed.save(place, plan["entry"])
        for old in feed.of_source(place, plan["source"]["id"], "failed"):
            (place.feed / f"{old['id']}.json").unlink(missing_ok=True)
        if plan["item"]:
            item = sources.Item(Path(plan["item"]["path"]), plan["item"]["kind"], id=plan["item"]["id"])
            if item.unchanged():
                item.remove()
        shutil.rmtree(folder, ignore_errors=True)


def by_hand(place: Place) -> None:
    """Takes in what a person changed in the pages themselves. No model."""
    here, last = feed.page_files(place), {}
    if place.last.is_dir():
        last = {p.relative_to(place.last).as_posix(): p.read_bytes() for p in place.last.rglob("*.md")}
    if not last:  # the first run on this computer
        for name, raw in here.items():
            place.write(place.last / name, raw)
        return
    pages, changes = {}, []
    for name in sorted({*here, *last}):
        if here.get(name) == last.get(name):
            continue
        old = parse(last.get(name, b"").decode("utf-8", "replace"), by_hand=True)[0]
        new = parse(here.get(name, b"").decode("utf-8", "replace"), by_hand=True)[0]
        new.title = new.title or old.title or Path(name).stem.replace("-", " ").capitalize()
        pages[name] = new
        changes += describe(name, old, new, {})
    if not pages:
        return
    for number, change in enumerate(changes, 1):
        change["id"] = number
    received = now().isoformat()
    said = [f"{c['page']}: {c['new'] or 'taken out: ' + c['old']}" for c in changes] or [
        "Only the form changed."
    ]
    text = sources.document("\n".join(f"- {line}" for line in said), title="Edited by hand")
    source_id = f"s-{sha(received.encode() + text)[:8]}"
    fresh = {(c["page"], c["new"]) for c in changes if c["new"]}
    for name, page in pages.items():
        for _, line in page.lines():
            if (name, line.text) in fresh or not line.refs:
                line.refs = [source_id]
    source = {
        "id": source_id, "title": "Edited by hand", "date": received[:10], "from": place.person, "link": "",
        "kind": "edit", "received": received, "name": "", "sha256": sha(text), "main": "original.md",
    }  # fmt: skip
    entry = blank(source) | {"summary": "Pages were changed by hand.", "changes": changes}
    make(
        place, entry=entry, pages=pages, expect=feed.digest(here), source=source,
        files={"original.md": text}, known=sources.known(place), item=None,
    )  # fmt: skip


def describe(name: str, old: Page | None, new: Page, quotes: dict[str, str]) -> list[dict]:
    """The changes of one page as the feed keeps them. Their numbers are given later."""
    before = {line.text: line.refs for _, line in old.lines()} if old else {}
    out = []
    for change in compare(old or Page(), new):
        quote, refs = quotes.get(change["new"], ""), before.get(change["old"], [])
        # title and about bring a page back that was emptied meanwhile
        whole = {"title": new.title, "about": new.about}
        out.append(
            {"id": 0, "page": name, **change, "quote": quote, "undone": False, "old_refs": refs, **whole}
        )
    return out


def blank(source: dict) -> dict:
    """An entry with nothing in it yet."""
    shown = {k: source.get(k, "") for k in ("id", "title", "date", "from", "link", "kind", "name")}
    return {
        "id": feed.new_id(source["id"]), "at": source["received"], "state": "done", "why": "",
        "source": shown, "summary": "", "changes": [], "not_taken": [], "left_out": [], "heard": [],
        "conflicts": [], "places": [], "gone": [], "seconds": 0,
    }  # fmt: skip

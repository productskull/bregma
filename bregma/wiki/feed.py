"""The record of every source that was processed, and taking changes back."""

import datetime as dt
import json
import re

from . import Changed, Missing, WikiError, sources
from .pages import EARLIER, INDEX, NAME, Line, Page, index, parse, render
from .place import WHERE, Place, one_line, sha, shown

ENTRY = re.compile(r"\d{8}T\d{9}-s-[0-9a-f]{8}")
PAGE_SIZE = 30
HEAD = "| Place | Link | Answers | In charge of | How to reach it | Changes | Last checked |"


def new_id(source_id: str) -> str:
    # with milliseconds, so that entries of one second keep their order
    return f"{dt.datetime.now():%Y%m%dT%H%M%S%f}"[:18] + f"-{source_id}"


def names(place: Place) -> list[str]:
    """Newest first."""
    found = place.feed.glob("*.json") if place.feed.is_dir() else []
    return sorted((p.stem for p in found if ENTRY.fullmatch(p.stem)), reverse=True)


def get(place: Place, entry_id: str) -> dict:
    if not ENTRY.fullmatch(entry_id):
        raise Missing("There is no such entry.")
    try:
        data = json.loads((place.feed / f"{entry_id}.json").read_bytes())
    except (OSError, ValueError):
        raise Missing("There is no such entry.") from None
    if not isinstance(data, dict) or data.get("id") != entry_id:
        raise Missing("This entry is damaged.")
    return data


def every(place: Place) -> list[dict]:
    out = []
    for name in names(place):
        try:
            out.append(get(place, name))
        except Missing:
            continue
    return out


def save(place: Place, entry: dict) -> None:
    place.write_json(place.feed / f"{entry['id']}.json", entry)


def needs(entry: dict) -> int:
    """How many things in it wait for the person."""
    return (
        (entry["state"] == "failed")
        + sum(not c["settled"] for c in entry["conflicts"])
        + sum(p["state"] == "suggested" for p in entry["places"])
        + sum(g["state"] == "open" for g in entry.get("gone", []))
    )


def of_source(place: Place, source_id: str, state: str) -> list[dict]:
    return [e for n in names(place) if n.endswith(source_id) and (e := get(place, n))["state"] == state]


def chosen(place: Place, before: str = "", only_needs: bool = False, page: str = "", source: str = ""):
    """(entries, whether there are more)."""
    out = []
    for entry in every(place):
        if before and entry["id"] >= before:
            continue
        if only_needs and not needs(entry):
            continue
        if page and not any(c["page"] == page for c in entry["changes"]):
            continue
        if source and entry["source"]["id"] != source:
            continue
        if len(out) == PAGE_SIZE:
            return out, True
        out.append(entry)
    return out, False


# Pages on disk --------------------------------------------------------------------------------


def page_files(place: Place) -> dict[str, bytes]:
    out = {}
    if place.wiki.is_dir():
        for path in sorted(place.wiki.rglob("*.md")):
            name = path.relative_to(place.wiki).as_posix()
            if name != INDEX and NAME.fullmatch(name) and not path.is_symlink():
                out[name] = path.read_bytes()
    return out


def load(place: Place) -> dict[str, Page]:
    return {n: parse(raw.decode("utf-8", "replace"), by_hand=True)[0] for n, raw in page_files(place).items()}


def write_page(place: Place, name: str, text: str | None) -> None:
    """A page and the copy that tells the next run whether a person changed it. None removes it."""
    for folder in (place.wiki, place.last):
        if text is None:
            (folder / name).unlink(missing_ok=True)
        else:
            place.write(folder / name, text.encode())


def write_index(place: Place) -> None:
    place.write(place.wiki / INDEX, index(load(place)).encode())


# What a person does with an entry -------------------------------------------------------------


def _take_back(page: Page, change: dict) -> bool:
    """The new line goes and the old one comes back. False when there is nothing left to do."""
    if change["kind"] != "added" and any(line.text == change["old"] for _, line in page.lines()):
        return False
    at, section = None, change["section"]
    if change["kind"] != "removed":
        found = page.drop(change["new"])
        if found is None:
            return False
        section, at, _ = found
    if change["kind"] == "added":
        return True
    earlier = page.earlier()
    old = next((line for line in earlier if line.text == change["old"]), None)
    if old:
        earlier.remove(old)
    refs = old.refs if old else change.get("old_refs", [])
    lines = page.section(section if section != EARLIER else "")
    lines.insert(len(lines) if at is None else at, Line(change["old"], refs))
    return True


def undo(place: Place, entry_id: str, change_id: int | None) -> dict:
    """The caller holds the lock."""
    entry = get(place, entry_id)
    wanted = [c for c in entry["changes"] if not c["undone"] and change_id in (None, c["id"])]
    if not wanted:
        raise Missing("There is nothing to undo here.")
    pages, known, done = load(place), sources.known(place), []
    for change in reversed(wanted):
        page = pages.get(change["page"])
        if page is None and change["kind"] != "added" and change.get("title"):
            page = pages[change["page"]] = Page(change["title"], change.get("about", ""))
        if page and _take_back(page, change):
            change["undone"] = True
            done.append(change["page"])
    if not done:
        raise Changed("The page has moved on since, so this cannot be undone any more. Correct it instead.")
    _write_pages(place, {name: pages[name] for name in done}, known)
    write_index(place)
    save(place, entry)
    return entry


def _write_pages(place: Place, pages: dict[str, Page], known: dict[str, dict]) -> None:
    path = place.wiki.relative_to(place.root)
    for name, page in pages.items():
        write_page(place, name, None if page.empty() else render(page, name, known, path))


def forget_failure(place: Place, entry_id: str) -> None:
    """The item is still in the inbox, so the next run takes it up again."""
    if get(place, entry_id)["state"] != "failed":
        raise Changed("This did not fail.")
    (place.feed / f"{entry_id}.json").unlink(missing_ok=True)


def settle(place: Place, entry_id: str, number: int) -> dict:
    entry = get(place, entry_id)
    if not 0 <= number < len(entry["conflicts"]):
        raise Missing("There is no such question.")
    entry["conflicts"][number]["settled"] = True
    save(place, entry)
    return entry


def decide_gone(place: Place, entry_id: str, number: int, keep: bool) -> dict:
    """A line that a new version no longer says stays, or moves to Earlier. The caller holds the lock."""
    entry = get(place, entry_id)
    if not 0 <= number < len(entry.get("gone", [])):
        raise Missing("There is no such line.")
    one = entry["gone"][number]
    if one["state"] != "open":
        return entry
    if not keep:
        page = load(place).get(one["page"])
        found = page.drop(one["line"]) if page else None
        if found is None:
            raise Changed("This line is not on the page any more.")
        until = shown(entry["source"]["date"] or entry["at"][:10])
        page.section(EARLIER).insert(0, Line(one["line"], found[2].refs, f"Until {until}."))
        _write_pages(place, {one["page"]: page}, sources.known(place))
        write_index(place)
    one["state"] = "kept" if keep else "out"
    save(place, entry)
    return entry


def take_place(place: Place, entry_id: str, number: int, take: bool) -> dict:
    entry = get(place, entry_id)
    if not 0 <= number < len(entry["places"]):
        raise Missing("There is no such place.")
    one = entry["places"][number]
    if one["state"] == "suggested":
        if take:
            _add_place(place, one)
        one["state"] = "accepted" if take else "dismissed"
        save(place, entry)
    return entry


def _add_place(place: Place, one: dict) -> None:
    """One more row at the end of the table. Everything else in the file stays."""
    if place.where.is_symlink():
        raise WikiError(f"{WHERE} is a link and was left as it is.")
    text = place.where.read_text("utf-8") if place.where.exists() else "# Where to look\n"
    cells = [one_line(one[k]).replace("|", "/") for k in ("name", "link", "answers", "in_charge_of")]
    lines = text.splitlines()
    rows = [i for i, line in enumerate(lines) if line.lstrip().startswith("|")]
    if rows:
        end = rows[0]
        while end < len(lines) and lines[end].lstrip().startswith("|"):
            end += 1
        columns = max(4, len(lines[rows[0]].strip().strip("|").split("|")))
    else:
        columns = HEAD.count("|") - 1
        lines += ["", HEAD, "|" + "---|" * columns]
        end = len(lines)
    lines.insert(end, "| " + " | ".join(cells + [""] * (columns - 4)) + " |")
    place.write(place.where, ("\n".join(lines) + "\n").encode())


def digest(files: dict[str, bytes]) -> dict[str, str]:
    return {name: sha(raw) for name, raw in files.items()}

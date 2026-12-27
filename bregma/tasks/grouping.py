"""Groups for a while: a view on the Tasks page for some tags, and clearing both afterwards."""

from .. import store as disk
from . import files, kept, show, tags, views
from .errors import Changed, Invalid, TaskError
from .store import TaskStore
from .terminal import FAILED, Stop, code_of, open_store, print_json


def _named(found: list[dict], title: str) -> dict | None:
    return next((v for v in found if v["name"].casefold() == title.casefold()), None)


def _save(store: TaskStore, version: str, found: list[dict], what: str, name: str) -> None:
    from ..now import log  # here, because it reads tasks itself

    views.save(store.root, version, found)
    log.words(store.root, log.COMMAND, what, name)


def _new_id(title: str, found: list[dict]) -> str:
    base, number = files.slug(title)[:36].strip("-") or "view", 1
    key = base
    while any(v["id"] == key for v in found):
        number += 1
        key = f"{base}-{number}"
    return key


def _wanted(args) -> dict:
    """The filters and the look that were asked for."""
    filters = {
        k: getattr(args, k) for k in ("status", "priority", "due", "project", "person") if getattr(args, k)
    }
    if args.focus:
        filters["focus"] = args.focus
    if args.tag:
        filters["tag"] = tags.checked(args.tag)
    if not filters:
        raise Stop("Give at least one filter, such as --tag.")
    look = {k: getattr(args, k) for k in views.CHOICES if getattr(args, k)}
    if len(args.tag) > 1 and "group" not in look and "lanes" not in look:
        look |= {"group": "tag", "lanes": "tag"}  # each tag is a group
    return {"filters": filters, **look}


def view(args) -> int:
    from ..server import launch

    store, title = open_store(args), args.title.strip()
    saved = views.load(store.root)
    found, old = saved["views"], _named(saved["views"], title)
    if args.remove:
        if not old:
            raise Stop(f"There is no view {title}.", FAILED)
        if len(found) == 1:
            raise Stop("The last view stays.", FAILED)
        _save(store, saved["version"], [v for v in found if v is not old], "removed the view", title)
        print_json({"removed": old}) if args.json else print(show.plain(f"removed: {old['name']}"))
        return 0
    if old and not args.replace:
        raise Stop(f"There is a view {old['name']} already. --replace changes it.", FAILED)
    made = {"id": old["id"] if old else _new_id(title, found), "name": title, **_wanted(args)}
    after = [made if v is old else v for v in found] if old else [*found, made]
    _save(store, saved["version"], after, "changed the view" if old else "added the view", title)
    live = launch.running(disk.state_dir(store.root))
    link = launch.view_page(live, made["id"]) if live else None
    if args.json:
        print_json({"view": _named(views.load(store.root)["views"], title), "link": link})
    else:
        print(show.plain(f"{'changed' if old else 'added'}: {title}") + (f"\n  {link}" if link else ""))
    return 0


def _tagged(store: TaskStore, wanted: list[str]) -> list:
    """Finished ones too: a group is worked through, so most of it is in the archive by now."""
    found = [*store._scan(store.folder, {}, False), *store._scan(store.archive, {}, True)]
    return [t for t in found if any(tags.under(tag, wanted) for tag in t.tags)]


def _without(found: list[dict], wanted: list[str]) -> tuple[list[dict], list[str], list[str]]:
    """(the views that stay, names of the removed, names of the changed). A view of the app only
    loses the filter, a view that was for these tags goes."""
    first = {v["id"] for v in views.defaults()}
    out, removed, changed = [], [], []
    for one in found:
        had = one["filters"]["tag"]
        left = [t for t in had if not tags.under(t, wanted)]
        if left == had:
            out.append(one)
        elif left or one["id"] in first:
            out.append({**one, "filters": {**one["filters"], "tag": left}})
            changed.append(one["name"])
        else:
            removed.append(one["name"])
    return out or views.defaults(), removed, changed


def clear(args) -> int:
    store, wanted = open_store(args), tags.checked(args.tags)
    saved = views.load(store.root)
    stay, removed, changed = _without(saved["views"], wanted)
    done, failed, changes, code, undo = [], [], [], 0, None
    found = _tagged(store, wanted)
    if store.unreadable:
        code = FAILED
    try:
        for task in found:
            left = [t for t in task.tags if not tags.under(t, wanted)]
            try:
                if not args.dry_run:
                    task = store.change(task.name, task.version, {"tags": left})
                    changes.append(store.last)
                done.append(task)
            except (TaskError, OSError) as err:
                code = max(code, code_of(err) if isinstance(err, TaskError) else FAILED)
                failed.append({"name": task.name, "error": str(err)})
    finally:
        undo = kept.keep(store.root, changes)
    if (removed or changed) and not args.dry_run:
        try:
            _save(store, saved["version"], stay, "cleared the views of", ", ".join(wanted))
        except (Changed, Invalid) as err:
            raise Stop(f"The tasks are cleared (undo: {undo}), the views are not: {err}", FAILED) from err
    if args.json:
        rows = [t.json() for t in done]
        print_json(
            {"tasks": rows, "views_removed": removed, "views_changed": changed, "failed": failed,
             "unreadable": store.unreadable, "undo": undo, "dry_run": args.dry_run}
        )  # fmt: skip
        return code
    would = "would clear" if args.dry_run else "cleared"
    rows = [f"{would}: {len(done)} tasks"] if done else []
    rows += [f"  {show.line(t)}" + ("  [archive]" if t.archived else "") for t in done]
    rows += [f"view {'would be ' if args.dry_run else ''}removed: {name}" for name in removed]
    rows += [f"view without the tag: {name}" for name in changed]
    rows += [f"not cleared: {f['name']}: {f['error']}" for f in failed]
    if store.unreadable:
        rows.append(f"{store.unreadable} files could not be read and may still have it.")
    if undo:
        rows.append(f"undo: {undo} (brings the tags back, not the views)")
    print(show.plain("\n".join(rows)) or "Nothing has that tag.")
    return code

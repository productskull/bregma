"""Tasks as lines for a terminal. Dates as YYYY-MM-DD, which is how the commands take them."""

from .model import Task

SHORT = 12  # characters of a version, enough to give it back


def plain(text: str) -> str:
    """Outside text for a terminal: no control sequences."""
    return "".join(c if c.isprintable() or c in "\n\t" else " " for c in text)


def _about(task: Task) -> list[str]:
    priority = task.shown_priority + (" by date" if task.lifted_by else "")
    dates = [f"{name} {day}" for name in ("scheduled", "due") if (day := getattr(task, name))]
    out = [*(dates or ["no date"]), priority]
    if task.status != "open":
        out.append(task.status + (f" {task.completed}" if task.closed and task.completed else ""))
    if task.project:
        out.append(task.project)
    if task.assignee:
        out.append("for " + ", ".join(task.assignee))
    if task.waiting_on:
        out.append(f"waiting on {task.waiting_on}")
    out += [f"#{tag}" for tag in task.tags]
    if task.checks["total"]:
        out.append(f"{task.checks['done']}/{task.checks['total']} ticked")
    return out


def line(task: Task) -> str:
    return plain(f"{task.name}@{task.version[:SHORT]}  {task.title}  ({'; '.join(_about(task))})")


def full(task: Task) -> str:
    rows = [line(task)]
    if task.archived:
        rows[0] += "  [archive]"
    for name in ("status", "priority", "scheduled", "due"):
        if raw := getattr(task, f"{name}_raw"):
            rows.append(f"  {name} in the file is not understood: {raw}")
    if not task.editable:
        rows.append("  This file can be read but not changed.")
    rows += [f"  {o['key']}: {o['value']}" for o in task.other or []]
    if task.note and task.note.strip():
        rows += ["", task.note.strip("\n"), ""]
    return plain("\n".join(rows))


def found(one) -> str:
    rows = [line(one.task) + ("  [archive]" if one.task.archived else "")]
    rows += [f"  {number}: {text.strip()[:300]}" for number, text in one.lines[:8]]
    if len(one.lines) > 8:
        rows.append(f"  and {len(one.lines) - 8} more lines")
    return plain("\n".join(rows))


def _value(value) -> str:
    return (", ".join(value) if isinstance(value, list) else value) or "empty"


def change(out: dict, add: str, words: str = "") -> str:
    parts = [words] if words else []
    parts += [f"{c['field']}: {_value(c['old'])} -> {_value(c['new'])}" for c in out.get("changes", [])]
    if add:
        parts.append("a line in the note")
    if out.get("dry_run"):
        head = "would change" if parts else "nothing to change"
        return plain(f"{head}: {line(out['task'])}\n  {'; '.join(parts)}".rstrip())
    if out["undo"] is None:
        return plain(f"nothing to change: {line(out['task'])}")
    return plain(f"{line(out['task'])}\n  {'; '.join(parts)}\n  undo: {out['undo']}")


def step(one) -> str:
    when = one.when[:16].replace("T", " ") or "not committed yet"
    rows = [f"{when}  {one.what}  {one.name}" + (f"  ({one.who})" if one.who else "")]
    rows += [f"  {f['field']}: {_value(f['old'])} -> {_value(f['new'])}" for f in one.fields]
    rows += [f"  {text[:300]}" for text in one.note[:20]]
    if len(one.note) > 20:
        rows.append(f"  and {len(one.note) - 20} more lines")
    return plain("\n".join(rows))

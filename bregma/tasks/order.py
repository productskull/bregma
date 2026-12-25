"""The one order of all tasks: a list of file names in `.bregma/order.json`."""

from pathlib import Path

from .. import store
from .files import same

NAME = "order.json"
LIMIT = 5000


def _names(data) -> list[str]:
    if data is None:
        return []
    if not isinstance(data, list) or not all(isinstance(n, str) for n in data):
        raise store.Damaged(f"{store.FOLDER}/{NAME} is damaged. It was left as it is.")
    return list({same(n): n for n in reversed(data)}.values())[::-1]


def read(root: Path) -> list[str]:
    """The order, or none when the file cannot be used."""
    try:
        return _names(store.load_file(root, NAME)[0])
    except store.Damaged:
        return []


def place(root: Path, name: str, above: list[str], before: str | None, existing: set[str]) -> list[str]:
    with store.lock(root):
        names = _names(store.load_file(root, NAME)[0])
        if len(names) > LIMIT:  # forget files that are gone only when the list has grown large
            names = [n for n in names if same(n) in existing]
        names = [n for n in names if same(n) != same(name)]
        placed = {same(n) for n in names}
        names += [n for n in above if same(n) not in placed]
        keys = [same(n) for n in names]
        if above:
            at = keys.index(same(above[-1])) + 1
        elif before and same(before) in keys:
            at = keys.index(same(before))
        else:  # everything below the drop point is without a place
            at = len(names)
        names.insert(at, name)
        store.save_file(root, NAME, names)
    return names

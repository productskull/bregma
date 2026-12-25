"""Small helpers for the task tests."""

from conftest import TODAY

from bregma import tasks, workspace


def put(root, name, data, folder="tasks"):
    path = root / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


def make(root, name, folder="tasks", **fields):
    block = "".join(f"{k}: {v}\n" if v != "" else f"{k}:\n" for k, v in fields.items())
    return put(root, name, f"---\n{block}---\nWater the beds.\n", folder)


def store(root):
    return tasks.TaskStore(root, workspace.load(root), TODAY)


def names(found):
    return [t.name for t in found]

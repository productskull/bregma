"""What is done, for each mailbox. Kept on this computer in `~/.bregma/<id>/mail-fetch.json`."""

from pathlib import Path

from .... import store

FILE = "mail-fetch.json"


class State:
    def __init__(self, root: Path):
        self.folder = store.state_dir(root)
        try:
            data = store.loads((self.folder / FILE).read_bytes())
            found = data["boxes"] if data["schema"] == 1 else {}
            self.boxes = {k: v for k, v in found.items() if isinstance(v, dict)}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.boxes = {}  # lost or damaged: start again, what is stored is not stored twice

    def of(self, name: str, place: str) -> dict:
        """The memory of one mailbox, to be changed in place. Empty when it is another place now."""
        found = self.boxes.get(name)
        if not found or found.get("place") != place or not isinstance(found.get("seen"), dict):
            found = self.boxes[name] = {"place": place, "seen": {}}
        return found["seen"]

    def save(self) -> None:
        with store.open_dir(self.folder.resolve()) as fd:
            store.write_atomic(fd, FILE, store.dumps({"schema": 1, "boxes": self.boxes}))

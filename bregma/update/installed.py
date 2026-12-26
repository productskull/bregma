"""How this Bregma was installed, which decides how it can be updated."""

import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .. import build

TOOL, CHECKOUT, OTHER = "tool", "checkout", "other"
RECEIPT = "uv-receipt.toml"


@dataclass(frozen=True)
class Installed:
    kind: str
    prefix: Path
    extras: tuple[str, ...] = ()

    @property
    def command(self) -> str:
        """Installs the newest version, whatever version or file the present one was tied to."""
        name = f'"bregma[{",".join(self.extras)}]"' if self.extras else "bregma"
        return f"uv tool install --upgrade {name}"


def _extras(receipt: Path) -> tuple[str, ...]:
    """What was asked for along with it, such as `mail`."""
    try:
        wanted = tomllib.loads(receipt.read_text("utf-8"))["tool"]["requirements"]
        [extras] = [r.get("extras", []) for r in wanted if r["name"] == "bregma"]
        return tuple(e for e in extras if re.fullmatch(r"[a-z0-9-]+", e))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ()


def look(package: Path = build.PACKAGE, prefix: str = sys.prefix) -> Installed:
    where = Path(prefix)
    if (package.parent / "ui" / "package.json").is_file():
        return Installed(CHECKOUT, where)
    if (where / RECEIPT).is_file():
        return Installed(TOOL, where, _extras(where / RECEIPT))
    return Installed(OTHER, where)

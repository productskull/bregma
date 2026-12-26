"""Checks that a tag, the package, the app and the changelog name the same version, and prints the section
of the changelog: python3 tools/release_check.py v0.14.0"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def section(changelog: str, version: str) -> str:
    """What the changelog says about one version, without its heading."""
    found = re.search(rf"(?ms)^## {re.escape(version)} \(\d\d\.\d\d\.\d{{4}}\)\n(.*?)(?=^## |\Z)", changelog)
    return found[1].strip() if found else ""


def problems(tag: str, root: Path = ROOT) -> list[str]:
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        return [f"{tag} is not a tag such as v0.14.0"]
    version, wrong = tag[1:], []
    for name, pattern in (
        ("pyproject.toml", r'(?m)^version = "([^"]+)"'),
        ("bregma/__init__.py", r'__version__ = "([^"]+)"'),
        ("ui/package.json", r'(?m)^  "version": "([^"]+)"'),
    ):
        found = re.search(pattern, (root / name).read_text("utf-8"))
        if found is None or found[1] != version:
            wrong.append(f"{name} says {found[1] if found else 'nothing'}, not {version}")
    if not section((root / "CHANGELOG.md").read_text("utf-8"), version):
        wrong.append(f"CHANGELOG.md has no section '## {version} (DD.MM.YYYY)'")
    return wrong


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if wrong := problems(sys.argv[1]):
        sys.exit("release: " + "\nrelease: ".join(wrong))
    print(section((ROOT / "CHANGELOG.md").read_text("utf-8"), sys.argv[1][1:]))

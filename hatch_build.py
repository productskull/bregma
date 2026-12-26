"""Stops a package without the interface: it would install and then have no pages to show."""

from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class NeedsTheInterface(BuildHookInterface):
    def initialize(self, version, build_data):
        if self.target_name != "wheel":
            raise SystemExit("Only a wheel is made, because the source needs Node: uv build --wheel")
        if version == "editable":  # a checkout builds the interface at its first start
            return
        if not (Path(self.root) / "bregma" / "web" / "index.html").is_file():
            raise SystemExit("The interface is not built. Run make build first, then uv build --wheel.")

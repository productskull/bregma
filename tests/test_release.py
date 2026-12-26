"""What a release needs: one version everywhere, a package only with the interface, workflows that are
pinned and can do no more than they must."""

import re
import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
check = runpy.run_path(str(ROOT / "tools/release_check.py"))
WORKFLOWS = sorted((ROOT / ".github/workflows").glob("*.yml"))


@pytest.fixture
def source(tmp_path):
    for name, text in {
        "pyproject.toml": '[project]\nversion = "1.2.3"\n',
        "bregma/__init__.py": '__version__ = "1.2.3"\n',
        "ui/package.json": '{\n  "version": "1.2.3"\n}\n',
        "CHANGELOG.md": "# Changelog\n\n## 1.2.3 (10.03.2030)\n\n- New.\n\n## 1.2.2 (09.03.2030)\n\n- Old.\n",
    }.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    return tmp_path


def test_a_release_needs_one_version_everywhere(source):
    assert check["problems"]("v1.2.3", source) == []
    assert check["section"]((source / "CHANGELOG.md").read_text(), "1.2.3") == "- New."
    assert len(check["problems"]("v1.2.4", source)) == 4
    assert check["problems"]("1.2.3", source) and check["problems"]("v1.2.3-x", source)
    (source / "bregma/__init__.py").write_text('__version__ = "1.2.2"\n')
    assert check["problems"]("v1.2.3", source) == ["bregma/__init__.py says 1.2.2, not 1.2.3"]


def test_this_source_names_one_version():
    version = re.search(r'__version__ = "([^"]+)"', (ROOT / "bregma/__init__.py").read_text())[1]
    assert check["problems"](f"v{version}") == []


def test_a_package_without_the_interface_is_not_built(tmp_path, monkeypatch):
    class Hook:
        def __init__(self, root, target):
            self.root, self.target_name = str(root), target

    interface = type(sys)("interface")
    interface.BuildHookInterface = Hook
    monkeypatch.setitem(sys.modules, "hatchling.builders.hooks.plugin.interface", interface)
    hook = runpy.run_path(str(ROOT / "hatch_build.py"))["NeedsTheInterface"]
    with pytest.raises(SystemExit, match="not built"):
        hook(tmp_path, "wheel").initialize("standard", {})
    hook(tmp_path, "wheel").initialize("editable", {})
    (tmp_path / "bregma/web").mkdir(parents=True)
    (tmp_path / "bregma/web/index.html").write_text("built")
    hook(tmp_path, "wheel").initialize("standard", {})
    with pytest.raises(SystemExit, match="Only a wheel"):
        hook(tmp_path, "sdist").initialize("standard", {})


def test_actions_are_pinned_and_permissions_are_small():
    assert [p.name for p in WORKFLOWS] == ["check.yml", "release.yml"]
    for path in WORKFLOWS:
        text = path.read_text()
        for used in re.findall(r"uses: (.+)", text):
            assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40} # v[\d.]+", used), f"{path.name}: {used}"
        assert "\npermissions:\n  contents: read\n" in text
        assert "secrets." not in text and "pull_request" not in text
    release = WORKFLOWS[1].read_text()
    assert release.count("id-token: write") == 1 and release.count("contents: write") == 1
    publish = release.split("\n  publish:")[1].split("\n  announce:")[0]
    assert "name: pypi" in publish and "needs: try" in publish and "id-token: write" in publish

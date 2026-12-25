import os

import pytest

from bregma import build


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    monkeypatch.delenv("BREGMA_SKIP_BUILD", raising=False)
    package = tmp_path / "src" / "bregma"
    package.mkdir(parents=True)
    (tmp_path / "src" / "ui").mkdir()
    (tmp_path / "src" / "ui" / "package.json").write_text("{}")
    (tmp_path / "src" / "ui" / "package-lock.json").write_text("{}")
    return package


def fake(package, code=0, output="noise"):
    calls = []

    def run(command, cwd):
        calls.append(command[1:])
        assert cwd == package.parent / "ui"
        if command[1] == "ci":
            (cwd / "node_modules").mkdir(exist_ok=True)
        else:
            (package / "web").mkdir(exist_ok=True)
            (package / "web" / "index.html").write_text("built")
        return code, output

    return run, calls


def ensure(package, run, said=None, find=lambda name: f"/bin/{name}"):
    return build.ensure(
        package, run=run, find=find, say=lambda text, **kw: None if said is None else said.append(text)
    )


def age(path, seconds):
    then = path.stat().st_mtime + seconds
    os.utime(path, (then, then))


def test_a_first_start_installs_and_builds_and_says_one_line(checkout, capsys):
    run, calls = fake(checkout)
    said = []
    assert ensure(checkout, run, said)
    assert calls == [["ci", "--ignore-scripts", "--no-audit", "--no-fund"], ["run", "build"]]
    assert len(said) == 1 and capsys.readouterr().out == ""


def test_a_current_build_is_left_alone_until_the_source_changes(checkout):
    run, calls = fake(checkout)
    ensure(checkout, run)
    age(checkout / "web" / "index.html", 10)
    calls.clear()
    assert not ensure(checkout, run)
    age(checkout.parent / "ui" / "package.json", 20)
    assert ensure(checkout, run)
    assert calls == [["run", "build"]]


def test_changes_in_node_modules_are_ignored(checkout):
    run, _ = fake(checkout)
    ensure(checkout, run)
    age(checkout / "web" / "index.html", 10)
    extra = checkout.parent / "ui" / "node_modules" / "extra.js"
    extra.write_text("x")
    age(extra, 100)
    assert not build.needed(checkout)


def test_a_newer_lock_file_installs_again(checkout):
    run, calls = fake(checkout)
    ensure(checkout, run)
    calls.clear()
    age(checkout.parent / "ui" / "package-lock.json", 100)
    ensure(checkout, run)
    assert [c[0] for c in calls] == ["ci", "run"]


def test_missing_node_gives_a_clear_message(checkout):
    with pytest.raises(build.BuildError, match="Node is needed"):
        ensure(checkout, fake(checkout)[0], find=lambda name: None)


def test_output_is_shown_only_when_a_step_fails(checkout):
    run, calls = fake(checkout, code=1, output="the reason")
    with pytest.raises(build.BuildError, match="the reason"):
        ensure(checkout, run)
    assert len(calls) == 1


def test_a_packaged_install_builds_nothing(tmp_path, checkout, monkeypatch):
    assert not build.needed(tmp_path / "installed" / "bregma")
    monkeypatch.setenv("BREGMA_SKIP_BUILD", "1")
    assert not ensure(checkout, fake(checkout)[0])

"""What setup reads from the computer, with stand-ins for its programs."""

import importlib

import pytest

from bregma.setup import system


@pytest.fixture
def real(nobody):
    """The real functions, which the other tests never see."""
    return importlib.reload(system)


def test_a_program_that_is_missing_fails_or_hangs_gives_nothing(real, tmp_path, monkeypatch):
    for name, does in (("fails", "echo no; exit 3"), ("hangs", "exec sleep 9"), ("bytes", "printf '\\377'")):
        (tmp_path / name).write_text(f"#!/bin/sh\n{does}\n")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/bin:/usr/bin")
    monkeypatch.setattr(real, "SECONDS", 0.2)
    for name in ("missing-program", "fails", "hangs", "bytes"):
        assert real._said(name) == ""


@pytest.mark.parametrize(
    ("said", "wanted"),
    [('(\n    "de-DE",\n    "en-US"\n)', "de"), ("(\n    en,\n    de\n)", "en"), ('("fr-FR", "de-AT")', "de"),
     ("(fr)", "en"), ("", "en")],
)  # fmt: skip
def test_the_first_language_there_are_templates_for(real, monkeypatch, said, wanted):
    monkeypatch.setattr(real, "_said", lambda *command: said)
    monkeypatch.setattr(real.sys, "platform", "darwin")
    for name in ("LC_ALL", "LANG"):
        monkeypatch.delenv(name, raising=False)
    assert real.language({"en": "", "de": ""}) == wanted


def test_the_name_falls_back_to_git(real, monkeypatch):
    monkeypatch.setattr(real.pwd, "getpwuid", lambda uid: (_ for _ in ()).throw(KeyError()))
    monkeypatch.setattr(real, "_said", lambda *command: "Robin Vale" if command[0] == "git" else "")
    assert real.person() == "Robin Vale"

"""What a workspace is missing, and writing exactly that. A file the person changed is never touched."""

import hashlib
import os
import re
import secrets
import shlex
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

from .. import __version__, store, theme, versions, workspace
from ..tasks.frontmatter import quote
from . import system

LANGUAGES = {"en": "English", "de": "Deutsch"}
OPTIONAL = tuple(key for key in workspace.FOLDER_KEYS if key != "tasks")
TEMPLATES = Path(__file__).parent / "templates"
# template: (the folder it belongs to, None for always; where it goes)
FILES = {
    "AGENTS.md": (None, "AGENTS.md"),
    "CLAUDE.md": (None, "CLAUDE.md"),
    "glossary.md": ("reference", "{folder}/glossary.md"),
    "task.md": (None, "templates/task.md"),
    "project.md": ("projects", "templates/project.md"),
    "person.md": ("people", "templates/person.md"),
    "meeting.md": ("notes", "templates/meeting.md"),
    "decision.md": ("notes", "templates/decision.md"),
    "where-to-look.md": ("wiki", "where-to-look.md"),
    "me.md": (None, "me.md"),
    "goals.md": ("notes", "goals.md"),
    "gitignore": (None, ".gitignore"),
    "role-log.md": ("notes", "templates/role-log.md"),
    "skill.md": (None, ".claude/skills/bregma/SKILL.md"),
    "skill-get-started.md": (None, ".claude/skills/get-started/SKILL.md"),
    "skill-build-tool.md": ("tools", ".claude/skills/build-tool/SKILL.md"),
    "skill-meeting-brief.md": ("notes", ".claude/skills/meeting-brief/SKILL.md"),
    "skill-meeting-notes.md": ("notes", ".claude/skills/meeting-notes/SKILL.md"),
    "skill-weekly-reset.md": ("notes", ".claude/skills/weekly-reset/SKILL.md"),
    "skill-plan-day.md": ("notes", ".claude/skills/plan-day/SKILL.md"),
    "skill-goals.md": ("notes", ".claude/skills/goals/SKILL.md"),
}
# only a start: from the first day on they are the person's, so a newer version is of no use
THEIRS = {"me.md", "goals.md", "gitignore", "glossary.md", "where-to-look.md"}
ONLY_WITH = re.compile(r"\[\[(\w+)\]\]")
BLANK = re.compile(r"\{\{(\w+)(?::(\w+))?\}\}")


class Refused(Exception):
    """Setup cannot go on. Nothing was written. The words are for the person."""


@dataclass
class Answers:
    name: str
    person: str = ""
    language: str = "en"
    without: tuple[str, ...] = ()
    base: str = theme.DEFAULT


@dataclass
class Plan:
    root: Path
    answers: Answers
    folders: list[str] = field(default_factory=list)  # to make, parents first
    files: dict[str, str] = field(default_factory=dict)  # to write: path and text
    kept: list[str] = field(default_factory=list)  # files that are there already
    updates: dict[str, str] = field(default_factory=dict)  # nobody changed them and there is a newer version
    newer: dict[str, str] = field(default_factory=dict)  # the person changed them, so they are only named
    old: dict[str, str] = field(default_factory=dict)  # from before there were marks, so they are only named
    made: dict[str, str] = field(default_factory=dict)  # what setup wrote, by path: the mark of its text
    version: str = __version__  # the newest Bregma that set the workspace up

    @property
    def ahead(self) -> bool:
        """A newer Bregma was here already, for example on another computer. Nothing is put back to older."""
        return self.version != __version__

    @property
    def behind(self) -> bool:
        """Whether this Bregma brings something newer. What is only a start for the person does not count."""
        return bool(self.updates) or any(name in self.made for name in self.files)


def mark(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def checked(answers: Answers) -> Answers:
    """The answers, cleaned. Raises Refused for one that cannot be used."""
    name = workspace.short_text(answers.name, 80)
    if name is None:
        raise Refused("The name must be one short line of text.")
    person = workspace.short_text(answers.person, 80) if answers.person.strip() else ""
    if person is None:
        raise Refused("Your name must be one short line of text.")
    if answers.language not in LANGUAGES:
        raise Refused(f"The language must be one of {', '.join(LANGUAGES)}.")
    if answers.base not in theme.BASES and answers.base != "custom":
        raise Refused(f"The colour must be one of {', '.join(theme.BASES)}.")
    if unknown := [key for key in answers.without if key not in OPTIONAL]:
        raise Refused(f"{', '.join(unknown)} cannot be left out. Possible: {', '.join(OPTIONAL)}.")
    without = tuple(key for key in OPTIONAL if key in answers.without)
    return Answers(name, person, answers.language, without, answers.base)


def before(root: Path) -> Answers:
    """The answers of the last setup, or the defaults. Values that cannot be used are left aside."""
    data, damaged = store.read_settings(root)
    if damaged:
        raise Refused(damaged)
    settings = workspace.load(root)
    language = data.get("language")
    known = data.get("setup")
    without = known.get("without") if isinstance(known, dict) else None
    return Answers(
        name=settings.name,
        person=(workspace.short_text(data.get("person"), 80) or "") if "person" in data else system.person(),
        language=language
        if isinstance(language, str) and language in LANGUAGES
        else system.language(LANGUAGES),
        without=tuple(k for k in OPTIONAL if isinstance(without, list) and k in without),
        base=settings.theme.base,
    )


def saved(root: Path) -> Answers | None:
    """The answers setup saved and nothing guessed, or None when setup never made this workspace."""
    data, damaged = store.read_settings(root)
    if damaged or not isinstance(data.get("setup"), dict):
        return None
    language, without = data.get("language"), data["setup"].get("without")
    settings = workspace.load(root)
    return Answers(
        name=settings.name,
        person=workspace.short_text(data.get("person"), 80) or "",
        language=language if isinstance(language, str) and language in LANGUAGES else "en",
        without=tuple(k for k in OPTIONAL if isinstance(without, list) and k in without),
        base=settings.theme.base,
    )


def behind(root: Path) -> bool:
    """Whether `bregma setup FOLDER --update` has something to bring. Only reads. A folder setup did not
    make, or cannot use, is never behind."""
    root = Path(root).resolve()
    try:
        answers = saved(root)
        return answers is not None and make(root, answers, again=False).behind
    except (Refused, store.Damaged, OSError):
        return False


def command(root: Path) -> str:
    return f"bregma setup {shlex.quote(str(root))} --update"


def _inside(root: Path, relative: str) -> Path:
    path = root / relative
    try:
        inside = path.resolve().is_relative_to(root)
    except (OSError, ValueError, RuntimeError):
        inside = False
    if not inside:
        raise Refused(f"{relative} leads outside the workspace.")
    return path


def _unused(root: Path, answers: Answers, settings: workspace.Settings) -> tuple[str, ...]:
    """What is left out, and what the wiki makes needless: its pages hold people and reference."""
    if "wiki" in answers.without:
        return (*answers.without, "sources")
    return answers.without + tuple(k for k in ("people", "reference") if not settings.folders[k].exists)


def _fill(text: str, answers: Answers, settings: workspace.Settings) -> str:
    def value(match: re.Match) -> str:
        kind, key = match[1], match[2]
        if kind == "folder":
            return settings.folders[key].path
        if kind == "field":
            return settings.fields[key]
        if kind == "time_zone":
            return system.time_zone()
        return {"name": answers.name, "person": answers.person, "archive": settings.archive}[kind]

    lines = []
    for line in text.splitlines(keepends=True):
        if match := ONLY_WITH.match(line):
            if match[1] == "person":
                wanted = answers.person
            elif match[1] == "no_wiki":
                wanted = "wiki" in answers.without
            else:
                wanted = match[1] not in answers.without
            if not wanted:
                continue
            line = line[match.end() :]
        if "{{field:scheduled}}" in line and not settings.fields["scheduled"]:
            continue  # a workspace whose files hold one date
        lines.append(re.sub(r"[ \t]+$", "", BLANK.sub(value, line), flags=re.MULTILINE))
    return "".join(lines)


def _version(root: Path) -> str:
    """This version, or the one that set the workspace up when that is newer."""
    known = store.read_settings(root)[0].get("setup")
    was = known.get("version") if isinstance(known, dict) else None
    return was if versions.newer(was, __version__) else __version__


def _made(root: Path) -> dict[str, str]:
    """What setup wrote the last time, by path. "" is a file from before there were marks."""
    known = store.read_settings(root)[0].get("setup")
    files = known.get("files") if isinstance(known, dict) else None
    files = files if isinstance(files, dict) else {}
    return {k: v for k, v in files.items() if isinstance(v, str)}


def _compare(plan: Plan, relative: str, path: Path, text: str, theirs: bool) -> None:
    """A file that is there: it stays, unless nobody changed it since setup wrote it."""
    was, new = plan.made.get(relative), mark(text.encode("utf-8"))
    try:
        here = mark(path.read_bytes()) if path.is_file() and not path.is_symlink() else ""
    except OSError:
        here = ""
    if theirs or not here or plan.ahead or new in (was, here):
        if here == new and not theirs:
            plan.made[relative] = new
        plan.kept.append(relative)
    elif here == was:
        plan.updates[relative] = text
    elif was:
        plan.newer[relative] = text
    else:  # nobody knows whether the person changed it
        plan.old[relative] = text


def make(root: Path, answers: Answers, again: bool = True) -> Plan:
    """Compares the folder with what a workspace has. Writes nothing. Without `again`, a file that setup
    wrote and the person deleted stays away."""
    root = Path(root).resolve()
    answers = checked(answers)
    if damaged := store.read_settings(root)[1]:
        raise Refused(damaged)
    settings = workspace.load(root)
    if wrong := [p for p in settings.problems if p.startswith(("folders", "tasks."))]:
        raise Refused(" ".join(wrong))
    plan = Plan(root, answers, made=_made(root), version=_version(root))
    unused = _unused(root, answers, settings)

    def want_folder(relative: str) -> None:
        path = _inside(root, relative)
        if path.is_dir() or relative in plan.folders:
            return
        if os.path.lexists(path):
            raise Refused(f"{relative} is there, but it is not a folder.")
        plan.folders.append(relative)

    for key in workspace.FOLDER_KEYS:
        if key not in unused:
            want_folder(settings.folders[key].path)
    want_folder(os.path.normpath(f"{settings.folders['tasks'].path}/{settings.archive}"))
    want_folder("templates")
    for template, (key, target) in FILES.items():
        if key in unused:
            continue
        relative = target.format(folder=settings.folders[key].path if key else "")
        path = _inside(root, relative)
        text = (TEMPLATES / answers.language / template).read_text("utf-8")
        # a name in a task file is a value of its block, so it is quoted where that needs it
        person = quote(answers.person) if template == "task.md" else answers.person
        values = Answers(answers.name, person, answers.language, unused, answers.base)
        text = _fill(text, values, settings)
        if os.path.lexists(path):
            _compare(plan, relative, path, text, template in THEIRS)
            continue
        if relative in plan.made and not again:
            continue
        if relative.startswith(".claude/"):
            want_folder(os.path.dirname(relative))
        plan.files[relative] = text
        if template not in THEIRS:
            plan.made[relative] = mark(text.encode("utf-8"))
    return plan


def _create(path: Path, data: bytes) -> bool:
    """Written beside it, flushed, then given its name, which fails when the name is taken."""
    with store.open_dir(path.parent.resolve()) as folder:
        tmp = f".{path.name}.{secrets.token_hex(6)}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=folder)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.link(tmp, path.name, src_dir_fd=folder, dst_dir_fd=folder)
        except FileExistsError:
            return False
        finally:
            with suppress(FileNotFoundError):
                os.unlink(tmp, dir_fd=folder)
        os.fsync(folder)
    return True


def _save_answers(plan: Plan) -> None:
    answers = plan.answers

    def change(data: dict) -> None:
        data.setdefault("schema", 1)
        data["name"] = answers.name
        data["language"] = answers.language
        if answers.person or "person" in data:
            data["person"] = answers.person
        look = data["theme"] if isinstance(data.get("theme"), dict) else {}
        if answers.base != "custom":  # a hue of one's own is only offered on the settings page
            look.pop("hue", None)
            look["base"] = answers.base
        data["theme"] = look
        kept = data["setup"] if isinstance(data.get("setup"), dict) else {}
        data["setup"] = kept | {
            "without": list(answers.without),
            "version": plan.version,
            "files": dict(sorted(plan.made.items())),
        }

    store.update_settings(plan.root, change)


def _update(plan: Plan, relative: str, text: str) -> bool:
    """The newer version, only over exactly what setup wrote."""
    path = _inside(plan.root, relative)
    with store.open_dir(path.parent.resolve()) as folder:
        if path.is_symlink() or not path.is_file() or mark(path.read_bytes()) != plan.made[relative]:
            return False
        store.write_atomic(folder, path.name, text.encode("utf-8"), 0o644)
    return True


def write(plan: Plan) -> list[str]:
    """Writes the plan. Returns the files that appeared or changed meanwhile and were left alone.

    The answers go first: if this stops half way, the next setup knows them and adds the rest.
    """
    for relative in plan.old:
        plan.made.setdefault(relative, "")  # named once, that is enough
    plan.root.mkdir(parents=True, exist_ok=True)
    _save_answers(plan)
    for relative in plan.folders:
        _inside(plan.root, relative).mkdir(parents=True, exist_ok=True)
    left = [
        relative
        for relative, text in plan.files.items()
        if not _create(_inside(plan.root, relative), text.encode("utf-8"))
    ]
    for relative, text in plan.updates.items():
        if _update(plan, relative, text):
            plan.made[relative] = mark(text.encode("utf-8"))
        else:
            left.append(relative)
    if left or plan.updates:
        for relative in set(left) & set(plan.files):
            plan.made.pop(relative, None)
        _save_answers(plan)  # with the marks of what was really written
    return left

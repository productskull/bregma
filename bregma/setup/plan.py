"""What a workspace is missing, and writing exactly that. A file that exists is never changed."""

import os
import re
import secrets
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

from .. import store, theme, workspace
from ..tasks.frontmatter import quote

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
    "skill.md": (None, ".claude/skills/bregma/SKILL.md"),
}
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
        person=workspace.short_text(data.get("person"), 80) or "",
        language=language if isinstance(language, str) and language in LANGUAGES else "en",
        without=tuple(k for k in OPTIONAL if isinstance(without, list) and k in without),
        base=settings.theme.base,
    )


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
        lines.append(re.sub(r"[ \t]+$", "", BLANK.sub(value, line), flags=re.MULTILINE))
    return "".join(lines)


def make(root: Path, answers: Answers) -> Plan:
    """Compares the folder with what a workspace has. Writes nothing."""
    root = Path(root).resolve()
    answers = checked(answers)
    before(root)  # damaged settings stop here
    settings = workspace.load(root)
    if wrong := [p for p in settings.problems if p.startswith(("folders", "tasks."))]:
        raise Refused(" ".join(wrong))
    plan = Plan(root, answers)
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
        if os.path.lexists(path):
            plan.kept.append(relative)
            continue
        if template == "skill.md":
            want_folder(os.path.dirname(relative))
        text = (TEMPLATES / answers.language / template).read_text("utf-8")
        # a name in a task file is a value of its block, so it is quoted where that needs it
        person = quote(answers.person) if template == "task.md" else answers.person
        values = Answers(answers.name, person, answers.language, unused, answers.base)
        plan.files[relative] = _fill(text, values, settings)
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
        data["setup"] = kept | {"without": list(answers.without)}

    store.update_settings(plan.root, change)


def write(plan: Plan) -> list[str]:
    """Writes the plan. Returns the files that appeared meanwhile and were left alone.

    The answers go first: if this stops half way, the next setup knows them and adds the rest.
    """
    plan.root.mkdir(parents=True, exist_ok=True)
    _save_answers(plan)
    for relative in plan.folders:
        _inside(plan.root, relative).mkdir(parents=True, exist_ok=True)
    return [
        relative
        for relative, text in plan.files.items()
        if not _create(_inside(plan.root, relative), text.encode("utf-8"))
    ]

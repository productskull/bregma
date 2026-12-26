"""`bregma setup`: the questions, the preview and the yes."""

import shlex
import shutil
import sys
from pathlib import Path

from .. import store, theme
from ..sync.git import Git, GitError, SyncProblem
from . import plan as plans
from .plan import LANGUAGES, OPTIONAL, Answers, Refused


def add_parser(commands) -> None:
    words = "make a folder a workspace: folders, templates, rules for agents, settings"
    sub = commands.add_parser("setup", help=words, description=words)
    sub.add_argument("folder", help="a new or existing folder")
    sub.add_argument("--name", help="name of the workspace; default: the folder's name")
    sub.add_argument("--person", help="your name")
    sub.add_argument("--language", choices=LANGUAGES, help="language of the files; default en")
    sub.add_argument("--without", metavar="FOLDERS", help=f"leave out any of {','.join(OPTIONAL)}")
    sub.add_argument("--theme", choices=theme.BASES, help=f"colour; default {theme.DEFAULT}")
    sub.add_argument("--git", action="store_true", help="start a git repository")
    sub.add_argument("--yes", action="store_true", help="ask nothing, defaults for the rest")
    sub.add_argument("--show", metavar="FILE", help="print the version of FILE this Bregma brings, and stop")
    sub.add_argument(
        "--update", action="store_true", help="only bring newer skills and templates, with the saved answers"
    )
    sub.set_defaults(func=run)


def _list(text: str) -> tuple[str, ...]:
    words = tuple(text.replace(",", " ").split())
    return () if words == ("none",) else words


def _ask(words: str, default: str) -> str:
    return input(f"{words} [{default}]: " if default else f"{words}: ").strip() or default


def _ask_yes(words: str) -> bool:
    return input(f"{words} [y/N]: ").strip().lower() in ("y", "yes")


def _until_usable(root: Path, answers: Answers, key: str, words: str) -> None:
    """Asks again until the answer can be used."""
    old = getattr(answers, key)
    while True:
        given = _ask(words, ", ".join(old) if key == "without" else old)
        setattr(answers, key, _list(given) if key == "without" else given)
        try:
            plans.checked(answers)
            return
        except Refused as err:
            print(f"  {err}")
            setattr(answers, key, old)


def _answers(root: Path, args) -> Answers:
    answers = plans.before(root)
    given = {
        "name": args.name,
        "person": args.person,
        "language": args.language,
        "without": None if args.without is None else _list(args.without),
        "base": args.theme,
    }
    for key, value in given.items():
        if value is not None:
            setattr(answers, key, value)
    plans.checked(answers)
    if args.yes:
        return answers
    questions = {
        "name": "Name of the workspace",
        "person": "Your name (can stay empty)",
        "language": f"Language of the files ({', '.join(LANGUAGES)})",
        "without": f"Folders to leave out ({', '.join(OPTIONAL)}, or none)",
        "base": f"Colour ({', '.join(theme.BASES)})",
    }
    for key, words in questions.items():
        if given[key] is None:
            _until_usable(root, answers, key, words)
    return answers


def _in_git(root: Path) -> bool:
    """Whether the folder, or the nearest one above it that exists, is in a repository."""
    here = next(path for path in (root, *root.parents) if path.is_dir())
    return any((path / ".git").exists() for path in (here, *here.parents))


def _show(plan: plans.Plan, git: bool) -> None:
    unknown = [name for name in plan.old if name not in plan.made]
    print(f"\n{plan.root}")
    for title, names in (
        ("New folders", [f"{name}/" for name in plan.folders]),
        ("New files", plan.files),
        ("Updated, nobody changed them since setup wrote them", plan.updates),
        ("Changed by you, so they stay. There is a newer version: --show FILE prints it", plan.newer),
        ("From an older Bregma or your own, not updated. --show FILE prints the present version", unknown),
        ("Already there, not changed", plan.kept + [name for name in plan.old if name in plan.made]),
    ):
        if names:
            print(f"\n{title}:")
            for name in names:
                print(f"  {name}")
    if git:
        print("A git repository will be started. Nothing is committed.")


def run(args) -> int:
    try:
        return _run(args)
    except Refused as err:
        print(f"bregma: {err} Nothing was written.", file=sys.stderr)
        return 2
    except EOFError:
        print("\nbregma: no answer. Nothing was written. With --yes it asks nothing.", file=sys.stderr)
        return 1


def _show_one(root: Path, name: str) -> int:
    plan = plans.make(root, plans.before(root))
    texts = plan.files | plan.updates | plan.newer | plan.old
    if name not in texts:
        raise Refused(f"There is no newer version of {name}.")
    print(texts[name], end="")
    return 0


def _leave(names: list[str]) -> None:
    for name in names:
        print(f"{name} was made or changed meanwhile and stays as it is.")


def _update(root: Path, yes: bool) -> int:
    """Newer skills and templates, without the questions."""
    answers = plans.saved(root)
    if answers is None:
        raise Refused(f"{root} was not made with setup. Run bregma setup {shlex.quote(str(root))} first.")
    plan = plans.make(root, answers, again=False)
    if plan.ahead:
        print(f"\n{root} was set up by Bregma {plan.version}, which is newer than this one. Nothing to do.")
        return 0
    if not plan.behind:  # the rest is not worth a question
        plan.folders, plan.files = [], {}
    plan.kept = []
    _show(plan, git=False)
    if not plan.behind:
        print("\nSkills and templates are up to date.")
        return 0
    if not yes and not _ask_yes("\nGo ahead?"):
        print("Nothing was written.")
        return 0
    _leave(plans.write(plan))
    print("Done.")
    return 0


def _run(args) -> int:
    root = Path(args.folder).expanduser().resolve()
    if root.exists() and not root.is_dir():
        raise Refused(f"{root} is not a folder.")
    if args.show:
        return _show_one(root, args.show)
    if args.update:
        return _update(root, args.yes)
    answers = _answers(root, args)
    git = not _in_git(root) and (args.git or (not args.yes and _ask_yes("Start a git repository?")))
    plan = plans.make(root, answers)
    _show(plan, git)
    print(f"\nYour answers go into {store.NAMED}.")
    if not args.yes and not _ask_yes("\nGo ahead?"):
        print("Nothing was written.")
        return 0
    _leave(plans.write(plan))
    failed = False
    if git:
        try:
            Git(root).run("init", "--quiet")
        except (GitError, SyncProblem):
            failed = True
            print("bregma: git could not be started. Everything else is done.", file=sys.stderr)
    print(f"\nDone. Open it with:\n  bregma open {shlex.quote(str(root))}")
    if shutil.which("claude"):
        print("\nThen start Claude Code in the folder and say: get me started")
    else:
        print("\nClaude Code was not found. The wiki and the skills need it, tasks work without.")
    return 1 if failed else 0

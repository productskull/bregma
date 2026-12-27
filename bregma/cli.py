"""`bregma open`, `serve`, `sign-out`, `setup`, `update` and the commands of jobs."""

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from . import build, store, workspace
from .briefs import cli as brief
from .chat import cli as card
from .jobs.mail import cli as mail
from .now import cli as now
from .server import app, launch, signin
from .setup import cli as setup
from .setup import plan as plans
from .status import cli as status
from .streak import cli as streak
from .summary import cli as summary
from .sync import cli as sync
from .tasks import cli as task
from .tools import cli as tool
from .update import cli as update
from .week import cli as week
from .wiki import cli as wiki


class Stop(Exception):
    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def _folder(given: str | None) -> Path:
    path = Path(given).expanduser() if given is not None else store.last_workspace()
    if path is None:
        raise Stop("no folder given and none remembered. Run: bregma open <folder>", 2)
    if not path.exists():
        raise Stop(f"{path} does not exist.", 2)
    if not path.is_dir():
        raise Stop(f"{path} is not a folder.", 2)
    return path.resolve()


def _port(text: str) -> int:
    port = int(text)
    if not 0 < port < 65536:
        raise ValueError
    return port


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bregma", description="A web home for a folder of plain files.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, words in (
        ("open", "start the server if needed and open the browser, signed in"),
        ("serve", "start the server only and print a sign-in address"),
        ("sign-out", "sign every browser out"),
    ):
        sub = commands.add_parser(name, help=words, description=words)
        sub.add_argument("folder", nargs="?", help="the workspace; default: the last one")
        if name != "sign-out":
            sub.add_argument("--port", type=_port, help="default 8800, then the next free one")
        if name == "open":
            sub.add_argument("--no-browser", action="store_true", help="only print the address")
    setup.add_parser(commands)
    update.add_parser(commands)
    _add_jobs(commands)
    return parser


def _add_jobs(commands) -> None:
    """Commands of jobs, where they are installed. Each sets `func`, which gives the exit code."""
    task.add_parser(commands)
    now.add_parser(commands)
    brief.add_parser(commands)
    sync.add_parser(commands)
    streak.add_parser(commands)
    summary.add_parser(commands)
    week.add_parser(commands)
    card.add_parser(commands)
    mail.add_parser(commands)
    status.add_parser(commands)
    wiki.add_parser(commands)
    tool.add_parser(commands)


def _start(args) -> None:
    root = _folder(args.folder)
    browser = args.command == "open" and not args.no_browser

    def show(url: str) -> None:
        print(url, flush=True)
        if browser:
            # its own thread: a slow browser must not hold up the server that has to answer it
            threading.Thread(target=webbrowser.open, args=(url,)).start()

    def behind() -> None:
        if plans.behind(root):
            print(f"Newer skills and templates are ready:\n  {plans.command(root)}", flush=True)

    state = store.state_dir(root)
    live = launch.running(state)
    if live:
        store.remember(root)
        behind()
        show(launch.link(state, live))
        return
    build.ensure()
    sock = launch.bind(args.port)
    port = sock.getsockname()[1]
    web = app.create_app(root, port=port)
    store.remember(root)

    def ready() -> None:
        print(f"Bregma for {workspace.load(root).name}. Local only, stop with Ctrl-C.", flush=True)
        behind()
        show(launch.link(state, {"port": port, "server": web.state.links.server}))

    launch.run(state, web, sock, ready)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if func := getattr(args, "func", None):
            return func(args)
        if args.command == "sign-out":
            root = _folder(args.folder)
            signin.rotate(store.state_dir(root))
            print("Every browser is signed out.")
        else:
            _start(args)
    except KeyboardInterrupt:
        return 0
    except Stop as err:
        print(f"bregma: {err}", file=sys.stderr)
        return err.code
    except (build.BuildError, store.Damaged, OSError) as err:
        print(f"bregma: {err}", file=sys.stderr)
        return 1
    return 0

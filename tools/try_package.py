"""Tries a finished package the way a new person gets it: python3 tools/try_package.py PATH-TO-WHEEL

Installs it with uv into an empty home, without Node and without the source, makes a workspace, starts the
server, opens the sign-in address, and checks that the page, its script and its style really arrive.
Needs only Python and uv. Touches nothing outside a temporary folder.
"""

import http.cookiejar
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

SECONDS = 60


def main(wheel: Path) -> None:
    uv = shutil.which("uv") or sys.exit("try: uv was not found")
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder).resolve()
        programs = home / "programs"
        programs.mkdir()
        (programs / "uv").symlink_to(uv)
        env = {
            "HOME": str(home),
            "PATH": f"{programs}:/usr/bin:/bin",
            "UV_TOOL_BIN_DIR": str(home / "bin"),
            "LANG": "en_US.UTF-8",
        }
        assert shutil.which("node", path=env["PATH"]) is None, "Node is here, so this proves nothing"

        def run(*command: str) -> None:
            print("$", " ".join(command), flush=True)
            subprocess.run(command, env=env, cwd=home, check=True, timeout=300, stdin=subprocess.DEVNULL)

        run(uv, "tool", "install", str(wheel.resolve()))
        bregma, garden = str(home / "bin" / "bregma"), home / "garden"
        run(bregma, "setup", str(garden), "--yes")
        assert (garden / "AGENTS.md").is_file(), "setup made no workspace"
        run(bregma, "setup", str(garden), "--update")
        serve(bregma, garden, env)
    print("The package works.")


def serve(bregma: str, garden: Path, env: dict) -> None:
    server = subprocess.Popen([bregma, "serve", str(garden)], env=env, stdout=subprocess.PIPE, text=True)
    watch = threading.Timer(SECONDS, server.kill)  # a server that never answers must not hang this
    watch.start()
    try:
        link = next((line.strip() for line in server.stdout if line.startswith("http://127.0.0.1:")), "")
        assert link, "the server gave no sign-in address"
        look(link)
        server.send_signal(signal.SIGINT)
        server.wait(10)
    finally:
        watch.cancel()
        if server.poll() is None:
            server.kill()
            server.wait()


def look(link: str) -> None:
    browser = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    base = link.split("/login")[0]

    def get(path: str) -> str:
        with browser.open(base + path, timeout=10) as answer:
            return answer.read().decode("utf-8", "replace")

    with browser.open(link, timeout=10) as answer:
        answer.read()
    page = get("/")
    parts = re.findall(r'(?:src|href)="(/assets/[^"]+\.(?:js|css))"', page)
    assert any(p.endswith(".js") for p in parts) and any(p.endswith(".css") for p in parts), page[:300]
    for part in parts:
        assert len(get(part)) > 1000, f"{part} is empty"
    assert '"token"' in get("/api/v1/bootstrap"), "the API does not answer"
    print(f"The page and {len(parts)} files arrived.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    os.umask(0o022)
    main(Path(sys.argv[1]))

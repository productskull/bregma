import json
import os
import re
import signal
import stat
import subprocess
import sys
import urllib.request
from http.cookiejar import CookieJar

import pytest

from bregma import cli


def run(args, capsys):
    code = cli.main(args)
    return code, capsys.readouterr()


def test_no_folder_and_none_remembered_is_one_line(capsys):
    code, out = run(["open"], capsys)
    assert code == 2 and out.err.count("\n") == 1 and "none remembered" in out.err


@pytest.mark.parametrize("command", ["open", "serve", "sign-out"])
def test_a_missing_folder_or_a_file_is_refused(tmp_path, capsys, command):
    (tmp_path / "a-file").write_text("")
    for name, words in (("missing", "does not exist"), ("a-file", "is not a folder")):
        code, out = run([command, str(tmp_path / name)], capsys)
        assert code == 2 and words in out.err and out.err.count("\n") == 1
    assert not (tmp_path / "missing").exists()


def serve(garden):
    env = {**os.environ, "BREGMA_SKIP_BUILD": "1", "PYTHONUNBUFFERED": "0"}
    command = [sys.executable, "-m", "bregma", "serve"] + ([str(garden)] if garden else [])
    return subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def address(process):
    for line in process.stdout:
        if line.startswith("http://127.0.0.1:"):
            return line.strip()
    raise AssertionError(process.stderr.read())


def test_serve_end_to_end(garden, state_home):
    (garden / "tasks" / "sow.md").write_text("---\nstatus: open\n---\n")
    server = serve(garden)
    try:
        url = address(server)
        base = url.split("/login")[0]
        web = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar())
        )
        assert web.open(url, timeout=5).status == 200
        data = json.load(web.open(f"{base}/api/v1/bootstrap", timeout=5))
        assert data["workspace"]["path"] == str(garden)
        with pytest.raises(urllib.error.HTTPError) as again:
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=5)
        assert again.value.code == 401

        state = next(p for p in state_home.iterdir() if p.is_dir())
        assert stat.S_IMODE((state / "web.json").stat().st_mode) == 0o600

        # a second start for the same folder only hands out a new address, also from memory
        second = serve(None)
        out, err = second.communicate(timeout=15)
        assert second.returncode == 0, err
        assert out.startswith(f"{base}/login?token=") and out.strip() != url

        server.send_signal(signal.SIGINT)
        out, err = server.communicate(timeout=15)
        assert server.returncode == 0, err
        assert "Traceback" not in err
        assert not (state / "web.json").exists()
    finally:
        if server.poll() is None:
            server.kill()
            server.communicate()
    assert not re.search("bregma", " ".join(os.listdir(garden)))

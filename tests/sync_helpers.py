"""Two copies of a garden with a bare repository between them. Real git, on this computer only."""

import subprocess

SETTINGS = '{"schema": 1, "sync": {"git": true}}\n'


def git(where, *args, ok=True):
    done = subprocess.run(["git", *args], cwd=where, capture_output=True, text=True)
    assert not ok or done.returncode == 0, done.stderr
    return done.stdout.strip()


def text(**fields):
    note = fields.pop("note", "Water the beds.\n")
    return "---\n" + "".join(f"{k}: {v}".rstrip() + "\n" for k, v in fields.items()) + f"---\n{note}"


RAKE = {"title": "Rake", "status": "open", "priority": "", "due": "", "project": "beds"}


def rake(**changed):
    return text(**{**RAKE, **changed})


def write(root, path, data):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(data)
    return file


def commit(root, message="By hand"):
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)


def send(root):
    """What the other computer does: commit, take in, push."""
    commit(root)
    git(root, "pull", "-q", "--rebase")
    git(root, "push", "-q")


def pair(tmp_path, files):
    bare, here, there = tmp_path / "bare.git", tmp_path / "here", tmp_path / "there"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare))
    git(tmp_path, "clone", "-q", str(bare), str(there))
    git(there, "checkout", "-q", "-B", "main")
    for path, data in files.items():
        write(there, path, data)
    commit(there)
    git(there, "push", "-q", "-u", "origin", "main")
    git(tmp_path, "clone", "-q", str(bare), str(here))
    return here.resolve(), there.resolve()

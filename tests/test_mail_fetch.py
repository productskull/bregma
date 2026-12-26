"""Fetching from a mailbox and a folder. The mailbox is a small server on this computer."""

import argparse
import ast
import datetime as dt
import json
import os
import shutil
import ssl
import subprocess
import time
from pathlib import Path

import pytest
from imap_server import Mailbox
from mail_fixtures import Client, Garden, read_answer

from bregma.jobs import mail as package
from bregma.jobs.mail import Stop, cli
from bregma.jobs.mail.fetch import fetch, imap
from bregma.jobs.mail.model import Model
from bregma.jobs.mail.settings import load


def raw(number, body="Please water the beds.", day=7, **over) -> bytes:
    heads = {"Message-ID": f"<m{number}@example.org>", "Subject": f"Bed {number}"} | over
    heads["Date"] = f"{day:02d} Dec 2026 09:00:00 +0000"
    return "".join(f"{k}: {v}\r\n" for k, v in heads.items() if v).encode() + b"\r\n" + body.encode()


@pytest.fixture
def garden(tmp_path, monkeypatch):
    monkeypatch.setenv("GARDEN_PASSWORD", "se cret")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return Garden(tmp_path / "garden")


@pytest.fixture
def box(garden):
    server = Mailbox()
    use(garden, server)
    yield server
    server.close()


def use(garden, server, **over):
    one = {
        "id": "home", "kind": "imap", "host": "127.0.0.1", "port": server.port, "security": "none",
        "user": "robin@example.org", "password_env": "GARDEN_PASSWORD",
    }  # fmt: skip
    garden.settings(fetch=[{k: v for k, v in (one | over).items() if v is not None}])


def go(garden, **how) -> dict:
    return fetch(garden.root, load(garden.root), **how)["mailboxes"][0]


def stored(garden) -> list[str]:
    files = (garden.root / "mail/raw").glob("*/*.json")
    return sorted(json.loads(f.read_text())["subject"] for f in files)


def command(*argv):
    parser = argparse.ArgumentParser()
    cli.add_parser(parser.add_subparsers(dest="command"))
    args = parser.parse_args(["mail", *map(str, argv)])
    return args.func(args)


# The mailbox -----------------------------------------------------------------------------------


@pytest.mark.parametrize("uid_last", [False, True])
def test_a_first_and_a_second_run(garden, box, uid_last):
    box.uid_last = uid_last
    box.add(3, raw(3), day="30-Nov-2026")  # before mail.start
    box.add(4, raw(4))
    box.add(9, raw(9))
    assert go(garden)["new"] == 2 and stored(garden) == ["Bed 4", "Bed 9"]
    box.commands.clear()
    row = go(garden)
    assert (row["new"], row["known"], row["failed"], row["problem"]) == (0, 0, 0, None)
    assert not box.said("FETCH")
    box.add(10, raw(10))
    assert go(garden)["new"] == 1 and "Bed 10" in stored(garden)


def test_old_mails_stay_out_when_the_first_run_found_nothing(garden, box):
    box.add(3, raw(3), day="30-Nov-2026")
    assert go(garden)["new"] == 0 and go(garden)["new"] == 0
    box.add(4, raw(4))
    assert go(garden)["new"] == 1 and stored(garden) == ["Bed 4"]


def test_missed_days_are_caught_up(garden, box):
    box.add(1, raw(1))
    go(garden)
    for number in range(2, 8):
        box.add(number, raw(number, day=6 + number), day=f"{6 + number:02d}-Dec-2026")
    assert go(garden)["new"] == 6 and len(stored(garden)) == 7


def test_nothing_in_the_mailbox_is_changed(garden, box):
    box.add(1, raw(1))
    go(garden)
    command("fetch", garden.root, "--check")
    words = {c.split()[1] if c.startswith("UID") else c.split()[0] for c in box.commands}
    assert words <= {"CAPABILITY", "LOGIN", "EXAMINE", "SEARCH", "FETCH", "LIST", "LOGOUT"}
    assert all("PEEK" in c for c in box.said("FETCH"))
    folder = Path(package.__file__).parent / "fetch"
    changing = {"store", "copy", "move", "append", "expunge", "create", "delete", "rename", "close"}
    calls = {
        (node.func.value.id, node.func.attr)
        for node in ast.walk(ast.parse((folder / "imap.py").read_text()))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
    }
    assert not {name for thing, name in calls if thing == "conn"} & changing


def test_a_changed_uidvalidity_starts_again_without_doubles(garden, box):
    box.add(8, raw(8))
    go(garden)
    box.validity = 8
    box.folders["INBOX"] = {}
    today = dt.date.today()
    day = f"{today.day:02d}-{imap.MONTHS[today.month - 1]}-{today.year}"
    garden_start = min(today, dt.date(2026, 12, 1)).isoformat()
    use(garden, box)
    data = json.loads((garden.root / ".bregma/workspace.json").read_text())
    data["mail"]["start"] = garden_start
    (garden.root / ".bregma/workspace.json").write_text(json.dumps(data))
    box.add(1, raw(8), day=day)
    box.add(2, raw(9), day=day)
    row = go(garden)
    assert (row["new"], row["known"]) == (1, 1) and stored(garden) == ["Bed 8", "Bed 9"]


def test_a_mail_with_a_decision_is_not_loaded_again(garden, box):
    box.add(1, raw(1))
    go(garden)
    garden.run(read_answer())
    for path in (garden.root / "mail/raw").glob("*/*.json"):
        path.unlink()
    shutil.rmtree(os.environ["BREGMA_STATE_DIR"])  # the memory is lost too
    box.commands.clear()
    assert go(garden)["known"] == 1 and stored(garden) == []
    assert not box.said("BODY.PEEK[]")


def test_a_line_that_breaks_goes_on_where_it_stopped(garden, box):
    for number in (1, 2, 3):
        box.add(number, raw(number))
    box.break_at = 2
    row = go(garden)
    assert row["new"] == 1 and row["problem"]["code"] == "offline"
    box.break_at = None
    box.commands.clear()
    assert go(garden)["new"] == 2 and stored(garden) == ["Bed 1", "Bed 2", "Bed 3"]
    assert box.said("SEARCH") == ["UID SEARCH UID 2:* SINCE 1-Dec-2026"]


def test_a_broken_mail_does_not_hold_up_the_others(garden, box):
    for number in (1, 2, 3):
        box.add(number, raw(number))
    box.refuse = {2}
    row = go(garden)
    assert (row["new"], row["failed"], row["needs_person"]) == (2, 1, [])
    assert go(garden)["needs_person"] == []
    assert go(garden)["needs_person"][0]["subject"] == "mail 2 in INBOX"
    box.commands.clear()
    assert go(garden)["failed"] == 0 and not box.said("FETCH")


def test_a_broken_mail_that_heals_is_stored(garden, box):
    box.add(2, raw(2))
    box.refuse = {2}
    go(garden)
    box.refuse = set()
    assert go(garden)["new"] == 1 and go(garden)["failed"] == 0


def test_a_large_mail_is_loaded_in_part(garden, box, monkeypatch):
    monkeypatch.setattr(imap, "LARGE", 5000)
    monkeypatch.setattr(imap, "PART", 1000)
    box.add(1, raw(1, "words " * 2000))
    assert go(garden)["partial"] == 1
    data = json.loads(next((garden.root / "mail/raw").glob("*/*.json")).read_text())
    assert data["partial"] is True and data["body_text"].startswith("words") and len(data["body_text"]) < 1000


def test_a_mail_without_an_id_is_stored_once(garden, box):
    box.add(1, raw(1, **{"Message-ID": None}))
    go(garden)
    assert go(garden, since=dt.date(2026, 12, 1))["known"] == 1 and len(stored(garden)) == 1


def test_since_brings_older_mails_and_leaves_the_mark(garden, box):
    box.add(3, raw(3, day=1), day="20-Nov-2026")
    box.add(4, raw(4))
    go(garden)
    row = go(garden, since=dt.date(2026, 11, 15))
    assert (row["new"], row["known"]) == (1, 1)
    box.add(5, raw(5))
    assert go(garden)["new"] == 1


def test_more_than_one_folder(garden, box):
    use(garden, box, folders=["INBOX", "Work [beds]"])
    box.add(1, raw(1))
    box.add(1, raw(2), folder="Work [beds]")
    assert go(garden)["new"] == 2
    use(garden, box, folders=["Gone"])
    assert go(garden)["problem"]["code"] == "missing"


def test_a_refused_sign_in_does_not_show_the_password(garden, box, monkeypatch, capsys):
    monkeypatch.setenv("GARDEN_PASSWORD", "wrong-one")
    assert command("fetch", garden.root) == 3
    said = capsys.readouterr()
    assert "did not accept" in said.out and "wrong-one" not in said.out + said.err
    assert go(garden)["problem"]["code"] == "refused"
    monkeypatch.delenv("GARDEN_PASSWORD")
    assert go(garden)["problem"]["code"] == "password"


def test_the_password_can_come_from_a_command(garden, box):
    box.add(1, raw(1))
    use(garden, box, password_env=None, password_command=["echo", "se cret"])
    assert go(garden)["new"] == 1
    use(garden, box, password_env=None, password_command=["false"])
    assert go(garden)["problem"]["code"] == "password"


def test_nobody_answers(garden, box):
    port = box.port
    box.close()
    use(garden, box, port=port)
    assert go(garden)["problem"]["code"] == "offline"


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")
def test_an_unknown_certificate_is_refused(garden, tmp_path):
    key, cert = tmp_path / "key.pem", tmp_path / "cert.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
         "-keyout", key, "-out", cert],
        check=True, capture_output=True,
    )  # fmt: skip
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server = Mailbox(context)
    use(garden, server, security="tls", host="localhost")
    assert go(garden)["problem"]["code"] == "certificate"
    assert not server.said("LOGIN")
    server.close()


# The settings ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "over, words",
    [
        ({"host": "imap.example.org"}, "only for a program on this computer"),
        ({"password": "x"}, "does not belong in the settings"),
        ({"password_env": None}, "password_env and password_command"),
        ({"password_command": ["echo"]}, "password_env and password_command"),
        ({"folders": ["a\r\nLOGOUT"]}, "folders"),
        ({"user": "a\nb"}, "user"),
        ({"port": 0}, "port"),
        ({"security": "maybe"}, "security"),
        ({"kind": "pigeon"}, "kind"),
        ({"id": "Home!"}, "id"),
    ],
)
def test_settings_that_are_refused(garden, box, over, words):
    use(garden, box, **over)
    with pytest.raises(Stop, match=words):
        go(garden)
    assert box.commands == []


def test_without_mailboxes_it_says_so_and_a_wrong_one_does_not_stop_a_plain_run(garden, capsys):
    assert command("fetch", garden.root) == 1
    assert "nothing to fetch from" in capsys.readouterr().err
    garden.settings(fetch="nonsense")
    assert command("run", garden.root) == 0


def test_a_new_mail_folder_is_kept_out_of_git(garden, box):
    box.add(1, raw(1))
    go(garden)
    assert not (garden.root / "mail/raw/.gitignore").exists()  # it was there before
    shutil.rmtree(garden.root / "mail")
    go(garden, since=dt.date(2026, 12, 1))
    assert (garden.root / "mail/raw/.gitignore").read_text() == "*\n"
    path = next((garden.root / "mail/raw").glob("*/*.json"))
    assert path.stat().st_mode & 0o777 == 0o600


# A folder --------------------------------------------------------------------------------------


@pytest.fixture
def club(garden, tmp_path):
    path = tmp_path / "club"
    (path / "sub").mkdir(parents=True)
    garden.settings(fetch=[{"id": "club", "kind": "folder", "path": str(path)}])
    return path


def put(path, content, age=120):
    path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
    os.utime(path, (time.time() - age,) * 2)


def test_a_folder_of_mails(garden, club, tmp_path):
    put(club / "a.eml", raw(1))
    tool = {"message_id": "<j@example.org>", "from": "a@example.org", "subject": "From a tool"}
    put(club / "sub/b.json", tool | {"body_text": "Hello", "date": "2026-12-08T10:00:00+00:00"})
    put(club / "readme.txt", b"no mail")
    put(tmp_path / "outside.eml", raw(9))
    (club / "link.eml").symlink_to(tmp_path / "outside.eml")
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in club.rglob("*") if p.is_file()}
    assert go(garden)["new"] == 2 and stored(garden) == ["Bed 1", "From a tool"]
    assert go(garden)["new"] == 0
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in club.rglob("*") if p.is_file()}


def test_a_file_that_is_still_being_written_waits(garden, club):
    put(club / "a.eml", raw(1), age=5)
    assert go(garden)["new"] == 0
    put(club / "a.eml", raw(1))
    assert go(garden)["new"] == 1


def test_a_file_that_is_no_mail_is_reported(garden, club):
    put(club / "a.json", b"{broken")
    put(club / "b.eml", raw(2))
    assert [go(garden)["failed"] for _ in range(2)] == [1, 1]
    assert go(garden)["needs_person"][0]["subject"] == "a.json"
    assert go(garden)["failed"] == 0 and stored(garden) == ["Bed 2"]


def test_a_missing_folder_and_one_inside_the_store(garden, club):
    garden.settings(fetch=[{"id": "club", "kind": "folder", "path": str(club / "gone")}])
    assert go(garden)["problem"]["code"] == "missing"
    garden.settings(fetch=[{"id": "club", "kind": "folder", "path": "mail"}])
    with pytest.raises(Stop, match="apart"):
        go(garden)


# The commands ----------------------------------------------------------------------------------


def test_fetch_says_what_the_status_check_looks_for(garden, box, capsys):
    box.add(1, raw(1))
    assert command("fetch", garden.root) == 0
    assert capsys.readouterr().out.splitlines() == ["home: 1 new", "Mail fetched: 1 new."]
    assert command("fetch", garden.root, "--json", "--only", "home") == 0
    assert json.loads(capsys.readouterr().out)["mailboxes"][0]["new"] == 0
    assert command("fetch", garden.root, "--only", "nobody") == 1


def test_check_writes_nothing(garden, box, capsys):
    box.add(1, raw(1))
    before = sorted(garden.root.rglob("*"))
    assert command("fetch", garden.root, "--check") == 0
    assert "INBOX: 1 waiting" in capsys.readouterr().out
    assert sorted(garden.root.rglob("*")) == before
    assert go(garden)["new"] == 1


def test_run_fetches_first_and_handles_what_is_there_when_a_mailbox_is_away(garden, box, monkeypatch, capsys):
    box.add(1, raw(1))
    client = Client(read_answer(), read_answer(title="Cut the hedge"))
    monkeypatch.setattr(Model, "ready", lambda self: setattr(self, "_client", client))
    assert command("run", garden.root, "--fetch", "--json") == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["created"]) == 1 and out["fetch"]["mailboxes"][0]["new"] == 1
    garden.mail("Another matter", "Cut the hedge, please.", message_id="<other@example.org>")
    monkeypatch.setenv("GARDEN_PASSWORD", "wrong")
    assert command("run", garden.root, "--fetch", "--json") == 3
    out = json.loads(capsys.readouterr().out)
    assert len(out["created"]) == 1 and out["fetch"]["mailboxes"][0]["problem"]["code"] == "refused"


def test_a_plain_run_opens_no_mailbox(garden, box):
    assert command("run", garden.root) == 0 and box.commands == []

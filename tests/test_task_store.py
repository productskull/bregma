"""Adding, finishing, the archive, undo, order and two writers."""

import os
import threading
import time
import unicodedata

import pytest
from conftest import TODAY, write_settings
from task_helpers import make, names, put, store

from bregma import tasks
from bregma.tasks import files


def finish(root, name, status="done"):
    s = store(root)
    return s, s.change(name, s.get(name).version, {"status": status})


def test_a_new_task(garden):
    s = store(garden)
    task = s.create({"title": "Öl für Größe: Été!", "priority": "untriaged"}, "Note")
    assert task.name == "oel-fuer-groesse-ete.md"
    assert (garden / "tasks" / task.name).read_text() == (
        '---\ntitle: "Öl für Größe: Été!"\nstatus: open\npriority: untriaged\nscheduled:\ndue:\n---\nNote'
    )
    assert s.create({"title": "Öl für Größe: Été!"}).name == "oel-fuer-groesse-ete-2.md"
    long = s.create({"title": "pear " * 40})
    assert len(long.name.removesuffix(".md")) <= 60
    assert len(s.create({"title": "pear " * 40}).name.removesuffix(".md")) <= 60
    assert s.create({"title": "🌱"}).name == "task.md"


def test_a_new_task_makes_the_tasks_folder(garden):
    (garden / "tasks").rmdir()
    assert store(garden).create({"title": "Rake"}).name == "rake.md"
    assert (garden / "tasks" / "rake.md").is_file()


def test_a_given_name_that_exists_is_refused(garden):
    make(garden, "a.md", title="A")
    make(garden, "b.md", folder="tasks/archive", title="B")
    for name in ["a.md", "b.md", "A.md"]:
        with pytest.raises(tasks.Changed):
            store(garden).create({"title": "x"}, name=name)
    for name in ["../c.md", "c.txt", ".c.md", "d/c.md"]:
        with pytest.raises(tasks.Invalid):
            store(garden).create({"title": "x"}, name=name)
    assert store(garden).create({"title": "x"}, name="mail-1.md").name == "mail-1.md"


def test_done_moves_to_the_archive_and_never_over_a_file(garden):
    make(garden, "a.md", title="A", status="open")
    old = make(garden, "a.md", folder="tasks/archive", title="Older").read_bytes()
    make(garden, "a-2.md", title="Another")
    s, task = finish(garden, "a.md")
    assert (task.name, task.status, task.completed) == ("a-3.md", "done", TODAY.isoformat())
    assert (garden / "tasks" / "archive" / "a.md").read_bytes() == old
    assert not (garden / "tasks" / "a.md").exists()
    assert names(store(garden).open()) == ["a-2.md"]
    assert names(store(garden).finished(7)) == ["a-3.md"]


def test_dropped_moves_too_and_open_moves_back(garden):
    path = make(garden, "a.md", title="A", status="open")
    before = path.read_bytes()
    _, task = finish(garden, "a.md", "dropped")
    assert task.status == "dropped" and not path.exists()
    _, task = finish(garden, task.name, "open")
    assert task.completed is None and path.exists()
    assert path.read_bytes() == before.replace(b"status: open\n", b"status: open\ncompleted:\n")


def test_finished_is_within_the_days(garden):
    for name, when in [("today", "2030-03-10"), ("six", "2030-03-04"), ("seven", "2030-03-03")]:
        make(garden, f"{name}.md", folder="tasks/archive", status="done", completed=when)
    make(garden, "nodate.md", folder="tasks/archive", status="done")
    assert names(store(garden).finished(7)) == ["today.md", "six.md"]
    assert len(store(garden).finished(30)) == 3


def test_the_archive_can_be_mapped(garden):
    write_settings(garden, {"tasks": {"archive": "../old/tasks"}})
    make(garden, "a.md", title="A")
    finish(garden, "a.md")
    assert (garden / "old" / "tasks" / "a.md").is_file()


@pytest.mark.parametrize("mapped", ["../..", "/tmp", ".", "out"])
def test_an_archive_outside_is_not_used(garden, tmp_path, mapped):
    (tmp_path / "beyond").mkdir()
    (garden / "tasks" / "out").symlink_to(tmp_path / "beyond")
    write_settings(garden, {"tasks": {"archive": mapped}})
    assert "tasks.archive" in store(garden).settings.problems[0]
    make(garden, "a.md", title="A")
    finish(garden, "a.md")
    assert (garden / "tasks" / "archive" / "a.md").is_file()
    assert not list((tmp_path / "beyond").iterdir())


def test_the_default_archive_may_not_lead_outside(garden, tmp_path):
    (tmp_path / "beyond").mkdir()
    (garden / "tasks" / "archive").symlink_to(tmp_path / "beyond")
    path = make(garden, "a.md", title="A")
    before = path.read_bytes()
    with pytest.raises(tasks.Invalid):
        finish(garden, "a.md")
    assert path.read_bytes() == before and not list((tmp_path / "beyond").iterdir())


def test_a_linked_tasks_folder_inside_the_workspace_works(garden):
    (garden / "tasks").rmdir()
    (garden / "real").mkdir()
    (garden / "tasks").symlink_to(garden / "real")
    make(garden, "a.md", title="A")
    _, task = finish(garden, "a.md")
    assert (garden / "real" / "archive" / task.name).is_file()


@pytest.mark.parametrize("hard_links", [True, False])
def test_a_crash_while_moving_loses_nothing(garden, monkeypatch, hard_links):
    if not hard_links:

        def no_links(*args, **kwargs):
            raise OSError(1, "not here")

        monkeypatch.setattr(files.os, "link", no_links)
    path = make(garden, "a.md", title="A", status="open")
    unlink = os.unlink

    def die(name, *args, **kwargs):
        if name == "a.md":
            raise KeyboardInterrupt  # the power goes
        return unlink(name, *args, **kwargs)

    monkeypatch.setattr(files.os, "unlink", die)
    with pytest.raises(KeyboardInterrupt):
        finish(garden, "a.md")
    copy = garden / "tasks" / "archive" / "a.md"
    if path.exists() and copy.exists():
        assert path.read_bytes() == copy.read_bytes()
    assert path.exists() or copy.exists()


def test_a_move_that_fails_leaves_the_file_as_it_was(garden, monkeypatch):
    path = make(garden, "a.md", title="A", status="open")
    before = path.read_bytes()

    def fail(*args, **kwargs):
        raise OSError("disk gone")

    monkeypatch.setattr(files, "move", fail)
    with pytest.raises(OSError):
        finish(garden, "a.md")
    assert path.read_bytes() == before


def test_undo_puts_the_exact_file_back(garden):
    path = put(garden, "a.md", b"\xef\xbb\xbf---\r\ntitle: A\r\nstatus:  open\r\n---\r\nx")
    before = path.read_bytes()
    s, task = finish(garden, "a.md")
    back = s.undo(s.last)
    assert back.name == "a.md" and path.read_bytes() == before
    assert not (garden / "tasks" / "archive" / task.name).exists()
    s.create({"title": "New"})
    assert s.undo(s.last) is None and not (garden / "tasks" / "new.md").exists()


def test_undo_leaves_a_file_that_has_changed_since(garden):
    make(garden, "a.md", title="A", status="open")
    s, task = finish(garden, "a.md")
    done = garden / "tasks" / "archive" / "a.md"
    done.write_text(done.read_text() + "more\n")
    with pytest.raises(tasks.Gone):
        s.undo(s.last)
    assert done.exists()
    s.create({"title": "B"})
    (garden / "tasks" / "b.md").unlink()
    with pytest.raises(tasks.Gone):
        s.undo(s.last)


def test_undo_never_writes_over_a_file_that_took_the_place(garden):
    make(garden, "a.md", title="A", status="open")
    s, _ = finish(garden, "a.md")
    newer = make(garden, "a.md", title="Newer").read_bytes()
    with pytest.raises(tasks.Gone):
        s.undo(s.last)
    assert (garden / "tasks" / "a.md").read_bytes() == newer


def test_the_journal_forgets_old_and_many_changes():
    now = [0.0]
    journal = tasks.Journal(clock=lambda: now[0])
    first = journal.add(tasks.Change())
    second = journal.add(tasks.Change())
    now[0] = 600
    assert journal.take(first) is not None and journal.take(first) is None
    now[0] = 601
    assert journal.take(second) is None
    keys = [journal.add(tasks.Change()) for _ in range(201)]
    assert journal.take(keys[0]) is None and journal.take(keys[1]) is not None


def test_names_are_found_composed_or_not(garden):
    nfd = unicodedata.normalize("NFD", "bäume.md")
    make(garden, nfd, title="Trees")
    s = store(garden)
    for name in ["bäume.md", nfd]:
        assert s.get(unicodedata.normalize("NFC", name)).title == "Trees"
    with pytest.raises(tasks.Changed):
        s.create({"title": "x"}, name="bäume.md")
    assert s.create({"title": "Baume"}).name == "baume.md"


def test_names_that_are_not_plain_are_refused(garden):
    make(garden, ".hidden.md", title="H")
    make(garden, "a.md", title="A")
    for name in ["..", "../tasks/a.md", "tasks/a.md", "a.md\0", ".hidden.md", "a\\b.md", "a", "A.MD"]:
        with pytest.raises(tasks.Missing):
            store(garden).get(name)


def test_two_writers_at_once(garden):
    make(garden, "a.md", title="A", status="open")
    version = store(garden).get("a.md").version
    results, gate = [], threading.Barrier(8)

    def write(number):
        gate.wait()
        try:
            store(garden).change("a.md", version, {"project": f"p{number}"})
            results.append("written")
        except tasks.Changed:
            results.append("changed")

    threads = [threading.Thread(target=write, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["changed"] * 7 + ["written"]


def test_appending_at_once_loses_nothing_and_new_names_do_not_clash(garden):
    make(garden, "a.md", title="A")

    def work(number):
        store(garden).append_note("a.md", f"line {number}")
        store(garden).create({"title": "Same"})

    threads = [threading.Thread(target=work, args=(n,)) for n in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    note = store(garden).get("a.md").note
    assert all(f"line {n}\n" in note for n in range(10))
    assert len(list((garden / "tasks").glob("same*.md"))) == 10


def test_order(garden):
    for name, due in [("a", ""), ("b", "2030-05-01"), ("c", ""), ("d", "2030-04-01"), ("e", "")]:
        make(garden, f"{name}.md", title=name, due=due)
    s = store(garden)
    assert names(s.open()) == ["d.md", "b.md", "a.md", "c.md", "e.md"]
    # dropped among those without a place: the ones above get one, in the order seen
    assert s.place("e.md", ["d.md", "b.md", "a.md"], "c.md") == ["d.md", "b.md", "a.md", "e.md"]
    assert names(s.open()) == ["d.md", "b.md", "a.md", "e.md", "c.md"]
    assert [t.place for t in s.open()] == [0, 1, 2, 3, None]
    # nothing above: right before `before`
    assert s.place("c.md", [], "d.md") == ["c.md", "d.md", "b.md", "a.md", "e.md"]
    # within the placed ones: right after the last of those above
    assert s.place("c.md", ["b.md"], "a.md") == ["d.md", "b.md", "c.md", "a.md", "e.md"]
    with pytest.raises(tasks.Missing):
        s.place("z.md", [], None)
    with pytest.raises(tasks.Invalid):
        s.place("a.md", "b.md", None)


def test_order_with_nothing_placed(garden):
    for name in "abc":
        make(garden, f"{name}.md", title=name)
    assert store(garden).place("c.md", [], "a.md") == ["c.md"]
    assert names(store(garden).open()) == ["c.md", "a.md", "b.md"]


def test_a_damaged_order_is_left_alone(garden):
    make(garden, "a.md", title="A")
    put(garden, "order.json", "{nope", folder=".bregma")
    assert store(garden).open()[0].place is None
    from bregma.store import Damaged

    with pytest.raises(Damaged):
        store(garden).place("a.md", [], None)
    assert (garden / ".bregma" / "order.json").read_text() == "{nope"


def test_a_thousand_tasks_are_listed_quickly(garden):
    for number in range(1000):
        make(garden, f"t{number}.md", title=f"Task {number}", status="open", due="2030-04-01")
    s = store(garden)
    start = time.perf_counter()
    assert len(s.open()) == 1000
    cold = time.perf_counter() - start
    start = time.perf_counter()
    assert len(s.open()) == 1000
    assert cold < 1 and time.perf_counter() - start < 0.2

import datetime as dt
import os

from conftest import TODAY, write_settings

from bregma import tasks, workspace


def add(garden, name, text):
    (garden / "tasks" / f"{name}.md").write_text(text, encoding="utf-8")


def task(garden, name, **fields):
    add(garden, name, "---\n" + "".join(f"{k}: {v}\n" for k, v in fields.items()) + "---\nNotes\n")


def day(offset):
    return (TODAY + dt.timedelta(days=offset)).isoformat()


def numbers(garden):
    return tasks.summary(garden, workspace.load(garden), TODAY)


def test_the_numbers_add_up_on_a_mixed_folder_with_boundary_days(client, garden):
    for offset in (-30, -1, 0, 1, 6, 7, 90):
        task(garden, f"d{offset}", due=day(offset))
    task(garden, "someday", title="Plant: the pears")
    task(garden, "waits", status="Waiting", due=day(-2))
    task(garden, "typo", due="next week")
    task(garden, "gone", status="done", due="nonsense")
    data = client.get("/api/v1/tasks/summary").json()
    assert data["folder"] == {"path": "tasks", "exists": True}
    assert data["today"] == "2030-03-10"
    assert data["due"] == {"overdue": 3, "today": 1, "week": 2, "later": 2, "none": 2}
    assert data["open"] == sum(data["due"].values()) == 10
    assert (data["overdue"], data["due_soon"], data["waiting"]) == (3, 3, 1)
    assert (data["bad_dates"], data["unreadable"]) == (1, 0)


def test_closed_statuses_are_not_counted(garden):
    for status in ["done", "Dropped", "CANCELLED", "archived", '"done"']:
        task(garden, "a", status=status)
        assert numbers(garden)["open"] == 0


def test_front_matter_is_read_line_by_line(garden):
    for text in [
        "\ufeff---\nstatus: done\n---\n",
        "---\r\nstatus: done\r\n---\r\n",
        "---\nstatus: 'done'\n---\n",
        "---\ntitle: Dig: then rest\nstatus: done\nmeta:\n  status: open\n---\n",
        "---\nstatus: done\n---\nstatus: open\n",
    ]:
        add(garden, "a", text)
        assert numbers(garden)["open"] == 0


def test_a_block_without_a_closed_status_counts_as_open(garden):
    for text in [
        "---\n---\n",
        "---\ntitle: Rake\n---\n",
        "---\nstatus:\n---\n",
        "---\nstatus: done\nno closing line\n",
    ]:
        add(garden, "a", text)
        assert numbers(garden)["open"] == 1


def test_a_file_without_a_block_is_not_a_task(garden):
    for text in ["", "# About these tasks\n", "Notes\n---\nstatus: open\n---\n"]:
        add(garden, "README", text)
        got = numbers(garden)
        assert (got["open"], got["unreadable"]) == (0, 0)


def test_due_dates(garden):
    for value, bucket, bad in [
        ("2030-03-10T23:00", "today", 0),
        ("2030-03-10 09:00", "today", 0),
        ('"2030-03-10"', "today", 0),
        ("", "none", 0),
        ('""', "none", 0),
        ("2030-02-30", "none", 1),
        ("20300310", "none", 1),
        ("10.03.2030", "none", 1),
    ]:
        task(garden, "a", due=value)
        got = numbers(garden)
        assert got["due"][bucket] == 1 and got["bad_dates"] == bad


def test_field_names_can_be_mapped(client, garden):
    write_settings(garden, {"tasks": {"fields": {"status": "state", "due": "date"}}})
    task(garden, "a", state="done")
    task(garden, "b", state="waiting", date=day(0), due=day(-5))
    got = client.get("/api/v1/tasks/summary").json()
    assert (got["open"], got["waiting"], got["due"]["today"]) == (1, 1, 1)


def test_only_markdown_files_directly_in_the_folder_count(garden):
    task(garden, "a")
    (garden / "tasks" / "archive").mkdir()
    task(garden, "archive/old")
    (garden / "tasks" / "folder.md").mkdir()
    (garden / "tasks" / "list.txt").write_text("---\n---\n")
    (garden / "tasks" / "._a.md").write_text("---\n---\n")
    assert numbers(garden)["open"] == 1


def test_links_leading_outside_and_unreadable_files_are_skipped(garden, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("---\n---\n")
    (garden / "tasks" / "out.md").symlink_to(outside)
    (garden / "tasks" / "broken.md").symlink_to(garden / "nowhere.md")
    os.mkfifo(garden / "tasks" / "pipe.md")
    task(garden, "locked")
    (garden / "tasks" / "locked.md").chmod(0)
    task(garden, "a")
    got = numbers(garden)
    assert got["open"] == 1
    assert got["unreadable"] == (4 if os.geteuid() else 3)


def test_only_the_start_of_a_file_over_2_mb_is_read(garden):
    add(garden, "big", "---\nstatus: open\n---\n" + "x" * 5_000_000)
    add(garden, "late", "---\n" + "x: y\n" * 20_000 + "status: done\n---\n" + "x" * 3_000_000)
    assert numbers(garden)["open"] == 2


def test_untriaged_tasks_are_counted_on_their_own(client, garden):
    task(garden, "new", priority="untriaged", due=day(-3), status="waiting")
    task(garden, "odd", priority="untriaged", due="soon")
    task(garden, "a", priority="critical")
    got = client.get("/api/v1/tasks/summary").json()
    keys = ("open", "untriaged", "overdue", "waiting", "bad_dates")
    assert [got[k] for k in keys] == [1, 2, 0, 0, 0]


def test_without_a_tasks_folder_every_number_is_zero(client, garden):
    (garden / "tasks").rmdir()
    got = client.get("/api/v1/tasks/summary").json()
    assert got["folder"] == {"path": "tasks", "exists": False}
    assert got["open"] == got["overdue"] == got["due_soon"] == got["waiting"] == 0
    assert set(got["due"].values()) == {0}

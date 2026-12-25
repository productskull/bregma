"""Sections 2, 3 and 7 of TASKS.md: how files are read and written."""

import datetime as dt
import random

import pytest
from conftest import TODAY, write_settings
from task_helpers import make, put, store

from bregma import tasks
from bregma.tasks import Change, frontmatter


def change(root, name, **values):
    s = store(root)
    return s, s.change(name, s.get(name).version, values)


@pytest.mark.parametrize(
    "data",
    [
        "---\ntitle: Rake\nstatus:   open  \nextra: [a, b]\n---\nNote\n",
        "\ufeff---\r\ntitle: Rake\r\nstatus:   open  \r\nextra: x\r\n---\r\nNote\r\nmore",
        "---\nstatus:   open  \ntitle: Rake\n---",
    ],
)
def test_only_the_changed_line_changes(garden, data):
    path = put(garden, "a.md", data)
    change(garden, "a.md", status="waiting")
    assert path.read_bytes() == data.encode().replace(b"status:   open  ", b"status:   waiting  ")


def test_bytes_that_are_not_utf8_stay(garden):
    data = b"---\ntitle: Rake\nodd: \xff\xfe\nstatus: open\n---\n\x80\r\n"
    path = put(garden, "a.md", data)
    change(garden, "a.md", status="waiting")
    assert path.read_bytes() == data.replace(b"status: open", b"status: waiting")


def test_a_new_field_goes_at_the_end_of_the_block_and_an_emptied_one_stays(garden):
    path = put(garden, "a.md", "---\r\ntitle: Rake\r\ndue: 2030-04-01\r\n---\r\n")
    change(garden, "a.md", project="beds", due=None)
    assert path.read_bytes() == b"---\r\ntitle: Rake\r\ndue:\r\nproject: beds\r\n---\r\n"
    change(garden, "a.md", due="2030-05-01", waiting_on=None, assignee=[])
    assert path.read_bytes() == b"---\r\ntitle: Rake\r\ndue: 2030-05-01\r\nproject: beds\r\n---\r\n"


@pytest.mark.parametrize(
    "value",
    [
        "Plant: the pears", "Door #2", "true", "null", "~", "42", "-3.5", "2030-01-01", "10:30",
        "- dash", "[x]", "{y}", "'single'", '"double"', "back\\slash", "ends:", "*star", "&and",
        "%p", "@at", "`tick", "|bar", ">gt", "?q", "#hash", "!bang", ",comma", "Ärger 🌱",
        "a\\nb", '"a" and "b"', "it's", "Off",
    ],
)  # fmt: skip
def test_a_value_is_quoted_so_it_reads_back(garden, value):
    put(garden, "a.md", "---\ntitle: Rake\n---\n")
    _, task = change(garden, "a.md", title=value, project=value)
    assert (task.title, task.project) == (value, value)
    again = store(garden).get("a.md")
    assert (again.title, again.project) == (value, value)


@pytest.mark.parametrize("value", ["Rake the leaves", "it's time", "a-b", "x:y", "C# beds"])
def test_a_plain_value_is_not_quoted(value):
    assert frontmatter.quote(value) == value


def test_quotes_are_read_back(garden):
    put(
        garden,
        "a.md",
        "---\ntitle: \"Say \\\"hi\\\" \\u00e4\"\nproject: 'Robin''s bed'\n"
        'status: "waiting" # for now\ndue: 2030-04-01 # soon\n---\n',
    )
    task = store(garden).get("a.md")
    assert (task.title, task.project, task.status) == ('Say "hi" ä', "Robin's bed", "waiting")
    assert task.due == "2030-04-01"
    _, task = change(garden, "a.md", status="open", due="2030-04-02")
    text = (garden / "tasks" / "a.md").read_text()
    assert "status: open # for now\n" in text and "due: 2030-04-02 # soon\n" in text


def test_the_same_meaning_leaves_the_bytes(garden):
    data = (
        "---\ntitle: 'Rake'\nstatus: Open\npriority: backlog\ndue: 2030-04-01T10:00\n"
        "assignee: robin,kim\n---\n"
    )
    path = put(garden, "a.md", data)
    change(
        garden, "a.md", title="Rake", status="open", priority="backlog", due="2030-04-01",
        assignee=["robin", "kim"], waiting_on="", completed=None,
    )  # fmt: skip
    assert path.read_text() == data


def test_unknown_words_are_shown_and_kept_until_changed(garden):
    path = put(garden, "a.md", "---\nstatus: Someday\npriority: P1\ndue: next week\n---\n")
    task = store(garden).get("a.md")
    assert (task.status, task.status_raw) == ("open", "Someday")
    assert (task.priority, task.priority_raw) == ("backlog", "P1")
    assert (task.due, task.due_raw) == (None, "next week")
    assert task.title == "a"
    change(garden, "a.md", project="beds")
    assert path.read_text() == "---\nstatus: Someday\npriority: P1\ndue: next week\nproject: beds\n---\n"
    change(garden, "a.md", status="open", priority="backlog", due=None)
    assert path.read_text() == "---\nstatus: open\npriority:\ndue:\nproject: beds\n---\n"


def test_mapped_names(garden):
    fields = {"title": "name", "status": "state", "due": "when", "assignee": "who", "completed": "ended"}
    write_settings(garden, {"tasks": {"fields": fields}})
    path = put(garden, "a.md", "---\nname: Rake\nstate: open\nwho: robin\nstatus: kept\n---\n")
    task = store(garden).get("a.md")
    assert (task.title, task.assignee) == ("Rake", ["robin"])
    assert task.other == [{"key": "status", "value": "kept"}]
    change(garden, "a.md", status="done", due="2030-04-01")
    assert (garden / "tasks" / "archive" / "a.md").read_text() == (
        "---\nname: Rake\nstate: done\nwho: robin\nstatus: kept\nwhen: 2030-04-01\nended: 2030-03-10\n---\n"
    )
    assert not path.exists()


def test_two_fields_cannot_share_a_name(garden):
    write_settings(garden, {"tasks": {"fields": {"status": "due"}}})
    settings = store(garden).settings
    assert settings.fields["status"] == "status" and "tasks.fields.status" in settings.problems[0]


def test_a_list_in_the_file_is_not_overwritten(garden):
    data = "---\ntitle: Rake\nassignee:\n  - robin\n  - kim\n---\n"
    path = put(garden, "a.md", data)
    with pytest.raises(tasks.Invalid):
        change(garden, "a.md", assignee=["ash"])
    assert path.read_text() == data


@pytest.mark.parametrize(
    "values",
    [
        {"title": ""}, {"title": "a\nb"}, {"title": "a\u2028b"}, {"title": "a\tb"}, {"title": 3},
        {"title": None}, {"project": "x" * 501}, {"status": "closed"}, {"status": None},
        {"priority": "high"}, {"due": "2030-02-30"}, {"due": "10.03.2030"}, {"due": "2030-01-01T10:00"},
        {"assignee": [1]}, {"colour": "red"}, {"project": "\ud800"},
    ],
)  # fmt: skip
def test_a_value_that_breaks_a_rule_writes_nothing(garden, values):
    path = make(garden, "a.md", title="Rake")
    before = path.read_bytes()
    with pytest.raises(tasks.Invalid):
        change(garden, "a.md", **values)
    assert path.read_bytes() == before


def test_a_block_without_an_end_is_read_only(garden):
    path = put(garden, "a.md", "---\ntitle: Rake\n")
    task = store(garden).get("a.md")
    assert not task.editable and "title: Rake" in task.note
    with pytest.raises(tasks.NotEditable):
        change(garden, "a.md", status="done")
    with pytest.raises(tasks.NotEditable):
        store(garden).append_note("a.md", "x")
    assert path.read_text() == "---\ntitle: Rake\n"


def test_a_file_over_2_mb_is_read_only(garden):
    put(garden, "a.md", "---\ntitle: Rake\n---\n" + "x" * (2 * 1024 * 1024))
    assert not store(garden).open()[0].editable
    with pytest.raises(tasks.NotEditable):
        change(garden, "a.md", status="waiting")


def test_links_are_read_only_and_must_stay_inside(garden, tmp_path):
    make(garden, "real.md", folder="elsewhere", title="Linked")
    (garden / "tasks" / "in.md").symlink_to(garden / "elsewhere" / "real.md")
    (tmp_path / "out.md").write_text("---\n---\n")
    (garden / "tasks" / "out.md").symlink_to(tmp_path / "out.md")
    s = store(garden)
    assert [(t.name, t.editable) for t in s.open()] == [("in.md", False)] and s.unreadable == 1
    with pytest.raises(tasks.NotEditable):
        change(garden, "in.md", status="done")
    with pytest.raises(tasks.Missing):
        store(garden).get("out.md")


def test_a_change_on_an_old_version_writes_nothing(garden):
    path = make(garden, "a.md", title="Rake")
    version = store(garden).get("a.md").version
    path.write_text("---\ntitle: Dig\n---\n")
    with pytest.raises(tasks.Changed) as caught:
        store(garden).change("a.md", version, {"status": "done"})
    assert caught.value.task.title == "Dig" and path.read_text() == "---\ntitle: Dig\n---\n"


def test_the_note_keeps_the_line_ends_and_appending_keeps_the_end(garden):
    path = put(garden, "a.md", "---\r\ntitle: Rake\r\n---\r\none\r\n")
    s = store(garden)
    assert s.get("a.md").note == "one\n"
    s.change("a.md", s.get("a.md").version, note="one\ntwo\n")
    assert path.read_bytes() == b"---\r\ntitle: Rake\r\n---\r\none\r\ntwo\r\n"
    s.append_note("a.md", "three")
    assert path.read_bytes().endswith(b"two\r\nthree\r\n")
    path = put(garden, "b.md", "---\ntitle: B\n---")
    s.append_note("b.md", "x\ny")
    assert path.read_bytes() == b"---\ntitle: B\n---\nx\ny"
    s.append_note("b.md", "z")
    assert path.read_bytes() == b"---\ntitle: B\n---\nx\ny\nz"


def test_a_checkbox_changes_its_line_only(garden):
    data = "---\r\ntitle: Rake\r\n---\r\n\r\n- [ ] dig\r\n```\r\n- [ ] not one\r\n```\r\n  1. [X] sow\r\n"
    path = put(garden, "a.md", data)
    s = store(garden)
    task = s.get("a.md")
    assert task.checks == {"done": 1, "total": 2}
    task = s.check("a.md", task.version, 1, "- [ ] dig", True)
    assert path.read_bytes() == data.encode().replace(b"- [ ] dig", b"- [x] dig")
    with pytest.raises(tasks.Changed):
        s.check("a.md", task.version, 1, "- [ ] dig", True)
    with pytest.raises(tasks.Changed):
        s.check("a.md", task.version, 99, "- [ ] dig", True)
    with pytest.raises(tasks.Invalid):
        s.check("a.md", task.version, 0, "", True)
    with pytest.raises(tasks.Invalid):
        s.check("a.md", task.version, "1", "- [x] dig", True)


def test_a_date_lifts_a_backlog_task_and_nothing_is_written(garden):
    def day(n):
        return (TODAY + dt.timedelta(days=n)).isoformat()

    for name, fields in {
        "late": {"due": day(-9)},
        "near": {"due": day(6), "priority": "backlog"},
        "far": {"due": day(7)},
        "new": {"due": day(0), "priority": "untriaged"},
        "crit": {"due": day(0), "priority": "critical"},
        "none": {},
    }.items():
        make(garden, f"{name}.md", title=name, **fields)
    before = {p.name: p.read_bytes() for p in (garden / "tasks").iterdir()}
    got = {t.title: (t.shown_priority, t.lifted_by) for t in store(garden).open()}
    assert got == {
        "late": ("prioritized", "due"),
        "near": ("prioritized", "due"),
        "far": ("backlog", None),
        "new": ("untriaged", None),
        "crit": ("critical", None),
        "none": ("backlog", None),
    }
    assert {p.name: p.read_bytes() for p in (garden / "tasks").iterdir()} == before


def _varied(rng):
    """One task file with the oddities hand-written ones have."""
    titles = ["Rake", "Sow: peas", "'Prune'", '"Dig \\"deep\\""', "Weed #3", "Kompost 🌱", "", "true"]
    lines = [
        f"title:{rng.choice([' ', '  ', ''])}{rng.choice(titles)}",
        f"status: {rng.choice(['open', 'Waiting', '', 'later', '"open"'])}{rng.choice(['', '  '])}",
        f"priority: {rng.choice(['', 'critical', 'backlog', 'high', 'untriaged'])}",
        f"due: {rng.choice(['', '2030-04-01', 'soon', 'null', '2030-04-01 # hm'])}",
        f"project: {rng.choice(['', 'beds', 'a: b'])}",
        f"mood : {rng.choice(['calm', '', '  ☀'])}",
    ]
    if rng.random() < 0.3:
        lines.append(rng.choice(["project: second", "status: done", "title: other"]))
    if rng.random() < 0.3:
        lines += ["tags:", "  - a", "# comment"]
    rng.shuffle(lines) if "tags:" not in lines else None
    eol = rng.choice(["\n", "\r\n"])
    note = rng.choice(["", "Note", "- [ ] dig", "a: b", "---"])
    text = eol.join(["---", *lines, "---", note]) + rng.choice([eol, ""])
    return rng.choice([b"", b"\xef\xbb\xbf"]) + text.encode()


def test_changing_one_field_changes_one_line_and_undo_restores_the_bytes(garden):
    rng = random.Random(7)
    values = {
        "title": "New: title",
        "status": "in-progress",
        "priority": "prioritized",
        "due": "2030-06-15",
        "project": "orchard",
        "assignee": ["ash", "kim"],
        "waiting_on": "the frost",
        "completed": "2030-01-02",
    }
    for number in range(400):
        data = _varied(rng)
        path = put(garden, "a.md", data)
        field = rng.choice(list(values))
        s, task = change(garden, "a.md", **{field: values[field]})
        got = getattr(task, field)
        assert got == values[field], (number, data)
        before, after = data.split(b"\n"), path.read_bytes().split(b"\n")
        if len(before) == len(after):
            assert sum(a != b for a, b in zip(before, after, strict=True)) <= 1, (number, data)
        else:
            added = next(i for i, (a, b) in enumerate(zip(before, after, strict=False)) if a != b)
            assert len(after) == len(before) + 1 and after[:added] + after[added + 1 :] == before
        assert s.last != Change() or data == path.read_bytes()
        if s.last != Change():
            s.undo(s.last)
        assert path.read_bytes() == data, number

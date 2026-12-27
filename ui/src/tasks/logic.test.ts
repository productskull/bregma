import { describe, expect, it } from "vitest";
import { task, TODAY, view } from "../test/tasks";
import {
  countView,
  groupTasks,
  inFocus,
  matches,
  select,
  sortTasks,
  typedTags,
  valuesOf,
  weekEnd,
} from "./logic";
import { NO_FILTERS } from "./views";

const names = (tasks: { name: string }[]) => tasks.map((t) => t.name.replace(".md", ""));
const only = (patch: Partial<typeof NO_FILTERS>) => ({ ...NO_FILTERS, ...patch });

describe("dates", () => {
  it("ends the week on Sunday", () => {
    expect(weekEnd("2026-12-25")).toBe("2026-12-27");
    expect(weekEnd("2026-12-27")).toBe("2026-12-27");
    expect(weekEnd("2026-12-28")).toBe("2027-01-03");
  });
});

describe("focus", () => {
  const today = (patch: Parameters<typeof task>[1]) => inFocus(task("a", patch), "today", TODAY);
  const week = (patch: Parameters<typeof task>[1]) => inFocus(task("a", patch), "week", TODAY);

  it("today holds critical, in progress, due today and overdue", () => {
    expect(today({ priority: "critical" })).toBe(true);
    expect(today({ status: "in-progress" })).toBe(true);
    expect(today({ due: TODAY })).toBe(true);
    expect(today({ due: "2026-12-01" })).toBe(true);
    expect(today({ due: "2026-12-26" })).toBe(false);
    expect(today({})).toBe(false);
  });

  it("this week holds critical, prioritized or lifted, and in progress", () => {
    expect(week({})).toBe(true);
    expect(week({ priority: "backlog", due: "2026-12-31" })).toBe(true);
    expect(week({ priority: "backlog", status: "in-progress" })).toBe(true);
    expect(week({ priority: "backlog" })).toBe(false);
  });

  it("this week takes a waiting task by its date, up to Sunday", () => {
    expect(week({ status: "waiting", due: "2026-12-27" })).toBe(true);
    expect(week({ status: "waiting", due: "2026-12-28" })).toBe(false);
    expect(week({ status: "waiting" })).toBe(false);
  });
});

describe("filters", () => {
  const a = task("a", { project: "house", assignee: ["robin", "kim"], due: "2026-12-20" });
  const b = task("b", { project: "pond", due: "2027-02-01" });
  const c = task("c", { status: "waiting", waiting_on: "the nursery" });
  const found = (patch: Partial<typeof NO_FILTERS>) =>
    names([a, b, c].filter((t) => matches(t, only(patch), TODAY)));

  it("takes several values of one filter as or, different filters as and", () => {
    expect(found({ project: ["house", "pond"] })).toEqual(["a", "b"]);
    expect(found({ project: ["house", "pond"], person: ["kim"] })).toEqual(["a"]);
  });

  it("reads an empty text as has none", () => {
    expect(found({ project: [""] })).toEqual(["c"]);
    expect(found({ person: [""] })).toEqual(["b", "c"]);
  });

  it("searches title, project and people", () => {
    expect(found({ text: "POND" })).toEqual(["b"]);
    expect(found({ text: "nursery" })).toEqual(["c"]);
  });

  it("filters by date ranges", () => {
    expect(found({ due: ["overdue"] })).toEqual(["a"]);
    expect(found({ due: ["later"] })).toEqual(["b"]);
    expect(found({ due: ["none"] })).toEqual(["c"]);
    expect(matches(task("d", { due: "2027-01-01" }), only({ due: ["7days"] }), TODAY)).toBe(true);
    expect(matches(task("d", { due: "2027-01-02" }), only({ due: ["7days"] }), TODAY)).toBe(false);
  });

  it("uses the priority a task is shown with", () => {
    const lifted = task("d", { priority: "backlog", due: TODAY });
    expect(matches(lifted, only({ priority: ["prioritized"] }), TODAY)).toBe(true);
    expect(matches(lifted, only({ priority: ["backlog"] }), TODAY)).toBe(false);
  });

  it("leaves untriaged out unless priority or focus asks", () => {
    const fresh = task("d", { priority: "untriaged" });
    expect(matches(fresh, NO_FILTERS, TODAY)).toBe(false);
    expect(matches(fresh, only({ priority: ["untriaged"] }), TODAY)).toBe(true);
    expect(matches(fresh, only({ focus: "triage" }), TODAY)).toBe(true);
  });
});

describe("what a screen holds", () => {
  const open = [task("a"), task("b", { priority: "untriaged", due: TODAY })];
  const done = [task("z", { status: "done" })];

  it("adds finished tasks on the board and when the status filter asks", () => {
    expect(names(select(view("x"), open, done, TODAY))).toEqual(["a"]);
    expect(names(select(view("x", { layout: "board" }), open, done, TODAY))).toEqual(["a", "z"]);
    expect(names(select(view("x", {}, { status: ["done"] }), open, done, TODAY))).toEqual(["z"]);
  });

  it("counts for the chips, with the close ones in Triage", () => {
    expect(countView(view("x"), open, TODAY)).toEqual({ total: 1, due: 0 });
    expect(countView(view("t", {}, { focus: "triage" }), open, TODAY)).toEqual({ total: 1, due: 1 });
  });
});

describe("sorting and grouping", () => {
  const tasks = [
    task("b-no-place", { due: "2027-01-02" }),
    task("a-second", { place: 2 }),
    task("c-first", { place: 1 }),
    task("d-no-place", { due: "2027-01-01" }),
  ];

  it("puts my order first, then date, then title", () => {
    expect(names(sortTasks(tasks, "order", TODAY))).toEqual([
      "c-first",
      "a-second",
      "d-no-place",
      "b-no-place",
    ]);
  });

  it("sorts by date with no date last, by title, and by file name for newest", () => {
    expect(names(sortTasks(tasks, "due", TODAY))[0]).toBe("d-no-place");
    expect(names(sortTasks(tasks, "due", TODAY))[3]).toBe("c-first");
    expect(names(sortTasks(tasks, "title", TODAY))[0]).toBe("a-second");
    expect(names(sortTasks(tasks, "newest", TODAY))[0]).toBe("d-no-place");
  });

  it("puts close dates first in Triage, then the newest", () => {
    const inbox = [task("a-old"), task("b-later", { due: "2027-03-01" }), task("c", { due: TODAY })];
    expect(names(sortTasks(inbox, "due", TODAY, true))).toEqual(["c", "b-later", "a-old"]);
  });

  it("orders priority groups and leaves out empty ones", () => {
    const list = [task("a", { priority: "backlog" }), task("b", { priority: "critical" })];
    expect(groupTasks(list, "priority", TODAY).map((g) => g.label)).toEqual(["Critical", "Backlog"]);
  });

  it("puts No project last and a task under each of its people", () => {
    const list = [task("a"), task("b", { project: "pond", assignee: ["robin", "kim"] })];
    expect(groupTasks(list, "project", TODAY).map((g) => g.label)).toEqual(["pond", "No project"]);
    expect(groupTasks(list, "person", TODAY).map((g) => [g.label, g.tasks.length])).toEqual([
      ["kim", 1],
      ["robin", 1],
      ["No one", 1],
    ]);
  });

  it("groups by date", () => {
    const list = [task("a", { due: "2026-12-30" }), task("b", { due: "2026-12-01" }), task("c")];
    expect(groupTasks(list, "due", TODAY).map((g) => g.label)).toEqual([
      "Overdue",
      "Next 7 days",
      "No date",
    ]);
  });

  it("lists the values the files hold", () => {
    const list = [task("a", { assignee: ["robin"] }), task("b", { assignee: ["kim", "robin"] })];
    expect(valuesOf(list, "person")).toEqual(["kim", "robin"]);
  });
});

describe("tags", () => {
  const both = task("both", { tags: ["groom/now", "own"] });
  const raw = task("raw", { priority: "untriaged", tags: ["groom/now"] });
  const none = task("none");
  const by = (tag: string[]) =>
    [both, raw, none].filter((t) => matches(t, { ...NO_FILTERS, tag }, TODAY)).map((t) => t.name);

  it("shows what has the tag, also before triage", () => {
    expect(by(["groom/now"])).toEqual(["both.md", "raw.md"]);
    expect(by([""])).toEqual(["none.md"]);
    expect(by([])).toEqual(["both.md", "none.md"]);
  });

  it("makes groups only of the tags the view is for", () => {
    const keys = (tags?: string[]) => groupTasks([both, none], "tag", TODAY, tags).map((b) => b.key);
    expect(keys()).toEqual(["groom/now", "own", ""]);
    expect(groupTasks([both], "tag", TODAY, ["groom/now"]).map((b) => b.key)).toEqual(["groom/now"]);
    expect(keys(["own", "", "groom/now"])).toEqual(["own", "", "groom/now"]);
  });

  it("writes typed tags one way", () => {
    expect(typedTags("#Quick wins, later,, Later")).toEqual(["quick-wins", "later"]);
  });
});

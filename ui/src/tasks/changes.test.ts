import { describe, expect, it } from "vitest";
import { task, TODAY } from "../test/tasks";
import {
  applyOrder,
  applySet,
  dropPosition,
  dropResult,
  inherited,
  moveBack,
  needsDateChoice,
} from "./changes";
import { NO_FILTERS } from "./views";

describe("changes", () => {
  it("lifts Backlog with a close date and lets it sink again", () => {
    const low = task("a", { priority: "backlog" });
    const close = applySet(low, { due: "2027-01-01" }, TODAY);
    expect([close.shown_priority, close.lifted_by]).toEqual(["prioritized", "due"]);
    expect(applySet(close, { due: "2027-01-02" }, TODAY).shown_priority).toBe("backlog");
  });

  it("asks only when Backlog would change nothing on screen", () => {
    const close = task("a", { due: TODAY });
    expect(needsDateChoice(close, { priority: "backlog" }, TODAY)).toBe(true);
    expect(needsDateChoice(close, { priority: "backlog", due: null }, TODAY)).toBe(false);
    expect(needsDateChoice(close, { priority: "critical" }, TODAY)).toBe(false);
    const fresh = task("b", { priority: "untriaged", due: TODAY });
    expect(needsDateChoice(fresh, { priority: "backlog" }, TODAY)).toBe(false);
  });

  it("gives the fields of the filters to a new task", () => {
    expect(inherited({ ...NO_FILTERS, project: ["house"], person: ["robin"] })).toEqual({
      priority: "backlog",
      project: "house",
      assignee: ["robin"],
    });
    expect(inherited({ ...NO_FILTERS, focus: "triage" }).priority).toBe("prioritized");
    expect(inherited({ ...NO_FILTERS, focus: "today" }).priority).toBe("prioritized");
    expect(inherited({ ...NO_FILTERS, priority: ["critical"] }).priority).toBe("critical");
    expect(inherited({ ...NO_FILTERS, status: ["waiting"] }).status).toBe("waiting");
    expect(inherited({ ...NO_FILTERS, project: [""] }).project).toBeUndefined();
  });
});

describe("order", () => {
  const places = (tasks: ReturnType<typeof task>[]) =>
    tasks
      .filter((t) => t.place !== null)
      .sort((a, b) => a.place! - b.place!)
      .map((t) => t.name);

  it("gives a place to what is above, then puts the task after it", () => {
    const tasks = [task("a"), task("b"), task("c")];
    const moved = applyOrder(tasks, { name: "c.md", above: ["a.md"], before: "b.md" });
    expect(places(moved)).toEqual(["a.md", "c.md"]);
  });

  it("goes right before the next one when nothing is above", () => {
    const tasks = [task("a", { place: 0 }), task("b", { place: 1 })];
    const moved = applyOrder(tasks, { name: "b.md", above: [], before: "a.md" });
    expect(places(moved)).toEqual(["b.md", "a.md"]);
  });

  it("finds the drop position, moving down, up and in from elsewhere", () => {
    const list = ["a", "b", "c"];
    expect(dropPosition(list, "a", "b")).toMatchObject({ above: ["b"], before: "c" });
    expect(dropPosition(list, "c", "a")).toMatchObject({ above: [], before: "a" });
    expect(dropPosition(list, "x", "b")).toMatchObject({ above: ["a"], before: "b" });
    expect(dropPosition(list, "x", null)).toMatchObject({ above: list, before: null });
    expect(dropPosition(list, "b", "b").moved).toBe(false);
  });

  it("knows how to put it back", () => {
    expect(moveBack(["a", "b", "c"], "b")).toEqual({ name: "b", above: ["a"], before: "c" });
    expect(moveBack(["a"], "x")).toBeNull();
  });
});

describe("drop", () => {
  const moved = task("a", { assignee: ["robin", "kim"] });
  const drop = (patch: Partial<Parameters<typeof dropResult>[0]>) =>
    dropResult({
      task: moved,
      group: "priority",
      from: { group: "prioritized", column: null },
      to: { group: "prioritized", column: null },
      names: ["a.md", "b.md"],
      over: "b.md",
      ownOrder: true,
      ...patch,
    });

  it("changes only the order between two tasks", () => {
    expect(drop({})).toMatchObject({ set: {}, order: { above: ["b.md"] }, unsorted: false });
    expect(drop({ over: "a.md" })).toBeNull();
  });

  it("says so when the list is not in my order", () => {
    expect(drop({ ownOrder: false })).toMatchObject({ order: null, unsorted: true });
  });

  it("changes the field of another group, then the order", () => {
    const to = { group: "critical", column: null };
    expect(drop({ to, names: ["b.md"] })).toMatchObject({
      set: { priority: "critical" },
      order: { above: [], before: "b.md" },
      back: null,
    });
  });

  it("changes project and person", () => {
    const to = { group: "", column: null };
    expect(drop({ group: "project", to })?.set).toEqual({ project: null });
    const person = drop({
      group: "person",
      from: { group: "robin", column: null },
      to: { group: "sam", column: null },
    });
    expect(person?.set).toEqual({ assignee: ["kim", "sam"] });
  });

  it("is off between groups of dates and into Untriaged", () => {
    expect(drop({ group: "due", to: { group: "later", column: null } })).toBeNull();
    expect(drop({ to: { group: "untriaged", column: null } })).toBeNull();
  });

  it("changes the status in another column, with no order for Done", () => {
    const from = { group: "", column: "open" as const };
    const result = drop({ group: "none", from, to: { group: "", column: "done" }, names: [] });
    expect(result).toMatchObject({ set: { status: "done" }, order: null });
  });
});

describe("tags", () => {
  const tagged = task("a", { tags: ["groom/now", "own"] });
  const drop = (to: string) =>
    dropResult({
      task: tagged, group: "tag", from: { group: "groom/now", column: null },
      to: { group: to, column: null }, names: [], over: null, ownOrder: true,
    })?.set;

  it("a drag changes one tag and leaves the others", () => {
    expect(drop("groom/drop")).toEqual({ tags: ["own", "groom/drop"] });
    expect(drop("")).toEqual({ tags: ["own"] });
  });

  it("a new task in a view for a tag gets it", () => {
    expect(inherited({ ...NO_FILTERS, tag: ["groom/now"] }).tags).toEqual(["groom/now"]);
  });
});
